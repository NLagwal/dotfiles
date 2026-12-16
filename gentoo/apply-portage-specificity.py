#!/usr/bin/env python3
"""Specificity / performance pass for /etc/portage.

Idempotent. Run as root:

    sudo python3 gentoo/apply-portage-specificity.py

Test against copies first:

    python3 gentoo/apply-portage-specificity.py --root /tmp/portage-copy \
        --repos-root /tmp/repos-copy

Covers:
  1. make.conf: COMMON_FLAGS, -fno-plt, RUSTFLAGS, EMERGE_DEFAULT_OPTS,
     FEATURES (ccache/compress-build-logs), CCACHE_*, -doc -examples,
     L10N without hi, PORTAGE_SCHEDULING_POLICY=best-effort.
     ACCEPT_KEYWORDS stays ~amd64; QEMU_SOFTMMU_TARGETS stays as-is.
  2. package.env mem profiles standardised + heavy packages pinned.
  3. librewolf rules removed and stale /var/db/repos/librewolf dropped.
  4. package.use quick fixes (mangohud typo, xorg-stuff, lua, redundant
     python targets, ffmpeg consolidation) + zzz_autounmask distributed
     into category files and removed.
"""
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/etc/portage", type=Path)
    ap.add_argument("--repos-root", default="/var/db/repos", type=Path)
    return ap.parse_args()


def read(path: Path) -> str:
    return path.read_text() if path.exists() else ""


def write_if_changed(path: Path, text: str) -> bool:
    if not path.exists() or path.read_text() != text:
        path.write_text(text)
        return True
    return False


def sub_if_changed(path: Path, old: str, new: str, changed: list[str], label: str) -> None:
    text = read(path)
    if old not in text:
        return
    if write_if_changed(path, text.replace(old, new, 1)):
        changed.append(label)


def ensure_rule(pkguse: Path, rel: str, atom: str, tokens: list[str], changed: list[str]) -> None:
    """Add tokens to an unversioned atom rule in package.use/<rel>."""
    p = pkguse / rel
    lines = p.read_text().splitlines() if p.exists() else []
    for i, ln in enumerate(lines):
        stripped = ln.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split()
        if parts[0] == atom:
            cur = parts[1:]
            merged = cur + [t for t in tokens if t not in cur]
            if merged != cur:
                lines[i] = " ".join([atom, *merged])
                write_if_changed(p, "\n".join(lines) + "\n")
                changed.append(f"package.use/{rel}: {atom} += {' '.join(tokens)}")
            return
    lines.append(" ".join([atom, *tokens]))
    write_if_changed(p, "\n".join(lines) + "\n")
    changed.append(f"package.use/{rel}: added {atom} {' '.join(tokens)}")


def drop_atom_lines(path: Path, atoms: list[str], changed: list[str], label: str) -> None:
    """Remove rule lines for the given atoms (and comment blocks glued above)."""
    if not path.exists():
        return
    lines = path.read_text().splitlines(True)
    drop: set[int] = set()
    for i, ln in enumerate(lines):
        first = ln.split()[0] if ln.split() and not ln.lstrip().startswith("#") else ""
        if first in atoms:
            drop.add(i)
            j = i - 1
            while j >= 0 and lines[j].lstrip().startswith("#"):
                drop.add(j)
                j -= 1
    if not drop:
        return
    out = "".join(ln for i, ln in enumerate(lines) if i not in drop)
    if write_if_changed(path, out.rstrip("\n") + "\n" if out.strip() else ""):
        changed.append(label)


def main() -> None:
    args = parse_args()
    root: Path = args.root
    pkguse = root / "package.use"
    changed: list[str] = []

    # ---------------------------------------------------------------- Batch 1
    mc = root / "make.conf"
    sub_if_changed(
        mc,
        'CFLAGS="-march=raptorlake -O2 -pipe"\n'
        'CXXFLAGS="${CFLAGS}"\n'
        'FCFLAGS="${CFLAGS}"\n'
        'FFLAGS="${CFLAGS}"\n'
        'RUSTFLAGS="${RUSTFLAGS} -C target-cpu=native"',
        'COMMON_FLAGS="-O2 -pipe -march=raptorlake -mtune=raptorlake"\n'
        'CFLAGS="${COMMON_FLAGS} -fno-plt"\n'
        'CXXFLAGS="${COMMON_FLAGS} -fno-plt"\n'
        'FCFLAGS="${COMMON_FLAGS}"\n'
        'FFLAGS="${COMMON_FLAGS}"\n'
        'RUSTFLAGS="${RUSTFLAGS} -C target-cpu=raptorlake"',
        changed,
        "make.conf: COMMON_FLAGS/-fno-plt/RUSTFLAGS=raptorlake",
    )
    sub_if_changed(
        mc,
        'EMERGE_DEFAULT_OPTS="--keep-going"',
        'EMERGE_DEFAULT_OPTS="--keep-going --color=y --with-bdeps=n --jobs=2 --load-average=20"',
        changed,
        "make.conf: EMERGE_DEFAULT_OPTS (--color, --with-bdeps=n, --jobs=2)",
    )
    sub_if_changed(
        mc,
        'FEATURES="parallel-fetch parallel-install candy pid-sandbox sandbox network-sandbox getbinpkg"',
        'FEATURES="parallel-fetch parallel-install pid-sandbox sandbox network-sandbox getbinpkg ccache compress-build-logs"\n'
        'CCACHE_DIR="/var/cache/ccache"\n'
        'CCACHE_MAXSIZE="15G"',
        changed,
        "make.conf: FEATURES += ccache compress-build-logs (-candy), CCACHE_DIR/MAXSIZE",
    )
    sub_if_changed(
        mc,
        'udev udisks mtp dist-kernel"',
        'udev udisks mtp dist-kernel -doc -examples"',
        changed,
        "make.conf: USE += -doc -examples",
    )
    sub_if_changed(
        mc,
        'L10N="en en-US ru de hi"',
        'L10N="en en-US ru de"',
        changed,
        'make.conf: L10N without hi',
    )
    mc_text = read(mc)
    pol = 'PORTAGE_SCHEDULING_POLICY="other"'
    if pol not in mc_text:
        if re.search(r"^PORTAGE_SCHEDULING_POLICY=.*$", mc_text, re.M):
            new_mc = re.sub(r"^PORTAGE_SCHEDULING_POLICY=.*$", pol, mc_text, flags=re.M)
        else:
            new_mc = mc_text + "\n" + pol + "\n"
        if write_if_changed(mc, new_mc):
            changed.append('make.conf: PORTAGE_SCHEDULING_POLICY="other" (best-effort is invalid)')

    # ---------------------------------------------------------------- Batch 3
    mem_profiles = {
        "env/vlow-mem.conf": 'MAKEOPTS="-j3 -l24"\n',
        "env/low-mem.conf": 'MAKEOPTS="-j6 -l24"\n',
        "env/mid-mem.conf": 'MAKEOPTS="-j9 -l24"\n',
    }
    for rel, want in mem_profiles.items():
        if write_if_changed(root / rel, want):
            changed.append(f"{rel}: {want.strip()}")

    mem_map = (
        "dev-qt/qtwebengine   vlow-mem.conf\n"
        "net-libs/webkit-gtk  vlow-mem.conf\n"
        "dev-lang/rust        vlow-mem.conf\n"
        "sys-devel/llvm       vlow-mem.conf\n"
        "media-libs/embree    vlow-mem.conf\n"
        "sys-devel/gcc        low-mem.conf\n"
        "net-libs/nodejs      low-mem.conf\n"
    )
    if write_if_changed(root / "package.env/mem", mem_map):
        changed.append("package.env/mem: standardised profiles + heavy package pins")

    # ---------------------------------------------------------------- librewolf
    drop_atom_lines(
        pkguse / "www-client",
        ["www-client/librewolf"],
        changed,
        "package.use/www-client: dropped dead www-client/librewolf rule",
    )
    build_env = root / "package.env/build"
    if build_env.exists():
        text = build_env.read_text()
        new = "\n".join(ln for ln in text.splitlines() if "librewolf" not in ln).strip()
        if write_if_changed(build_env, new + "\n" if new else ""):
            changed.append("package.env/build: dropped dead librewolf entry")

    repos_conf = read(root / "repos.conf/eselect-repo.conf") + "".join(
        f.read_text() for f in (root / "repos.conf").glob("*.conf")
    )
    installed_repos: set[str] = set()
    for repo_file in Path("/var/db/pkg").glob("*/*/repository"):
        try:
            installed_repos.add(repo_file.read_text().strip())
        except OSError:
            continue
    world_text = read(Path("/var/lib/portage/world"))
    for name in ("librewolf", "another-brave-overlay", "gentoo-zh"):
        repo_dir = args.repos_root / name
        if not repo_dir.exists():
            continue
        if (
            name in installed_repos
            or f"::{name}" in world_text
            or re.search(rf"^\[{re.escape(name)}\]", repos_conf, re.M)
        ):
            continue
        try:
            shutil.rmtree(repo_dir)
            changed.append(f"removed stale unconfigured overlay {repo_dir}")
        except OSError as exc:
            changed.append(f"WARNING: could not remove {repo_dir}: {exc}")

    # ---------------------------------------------------------------- Batch 5
    # mangohud typo
    sub_if_changed(
        pkguse / "games-util",
        "games-util/mangohud mangoapp magohudctl mangoplot xnvctrl",
        "games-util/mangohud mangoapp mangohudctl mangoplot xnvctrl",
        changed,
        "package.use/games-util: fixed typo magohudctl -> mangohudctl",
    )
    # redundant python target pins
    drop_atom_lines(
        pkguse / "games-util",
        ["games-util/ProtonUp-Qt"],
        changed,
        "package.use/games-util: dropped redundant python_targets_python3_13 (ProtonUp-Qt)",
    )
    drop_atom_lines(
        pkguse / "dev-python",
        ["dev-python/nuitka"],
        changed,
        "package.use/dev-python: dropped redundant python_targets_python3_13 (nuitka)",
    )
    # lua unpin
    sub_if_changed(
        pkguse / "lua",
        ">=dev-lua/lgi-0.9.2_p20260407 lua_targets_luajit",
        "dev-lua/lgi lua_targets_luajit",
        changed,
        "package.use/lua: unpinned dev-lua/lgi",
    )
    # gtkmm:3 requires gtk+3[X=] - global X is on, so dev-cpp/gtkmm -X breaks the
    # dependency graph (REQUIRED_USE/`X=` mismatch with x11-libs/gtk+). Let the
    # profile's global X apply.
    devcpp = pkguse / "dev-cpp"
    if devcpp.exists():
        lines = [ln for ln in devcpp.read_text().splitlines() if ln.strip() != "dev-cpp/gtkmm -X"]
        if write_if_changed(devcpp, "\n".join(lines) + ("\n" if lines else "")):
            changed.append("package.use/dev-cpp: dropped 'dev-cpp/gtkmm -X' (must match gtk+ X=)")
        if not lines:
            devcpp.unlink()

    # xorg-stuff is pure global-X restatement now that wayland-only is gone
    xorg = pkguse / "xorg-stuff"
    if xorg.exists() and not any(
        " -X" in ln or ln.rstrip().endswith("-X") for ln in xorg.read_text().splitlines()
    ):
        xorg.unlink()
        changed.append("removed package.use/xorg-stuff (restated global USE=X)")

    # ffmpeg consolidation: net-p2p (x264) + zzz entries -> package.use/media-video
    drop_atom_lines(
        pkguse / "net-p2p",
        [">=media-video/ffmpeg-7.1.1-r1"],
        changed,
        "package.use/net-p2p: moved versioned ffmpeg x264 rule to package.use/media-video",
    )
    rules: list[tuple[str, str, list[str]]] = [
        ("media-video", "media-video/ffmpeg", ["opus", "x264", "x265", "sdl"]),
        ("dev-libs", "dev-libs/libportal", ["gtk", "qt6"]),
        ("dev-python", "dev-python/pillow", ["tiff", "webp", "lcms", "jpeg2k"]),
        ("dev-python", "dev-python/pyqt6", ["svg", "websockets"]),
        ("dev-python", "dev-python/pyside", ["uitools"]),
        ("dev-python", "dev-python/matplotlib", ["gtk3"]),
        ("dev-qt", "dev-qt/qtmultimedia", ["qml"]),
        ("dev-util", "dev-util/mamba", ["python"]),
        ("dev-util", "dev-util/astyle", ["java"]),
        ("dev-cpp", "dev-cpp/cpptrace", ["unwind"]),
        ("media-libs", "media-libs/freetype", ["harfbuzz"]),
        ("media-libs", "media-libs/harfbuzz", ["icu"]),
        ("media-libs", "media-libs/tiff", ["jpeg"]),
        ("media-libs", "media-libs/mlt", ["qt6", "ffmpeg", "xml", "sdl", "frei0r"]),
        ("media-libs", "media-libs/opencv", ["contribdnn", "features2d"]),
        ("media-libs", "media-libs/leptonica", ["png", "jpeg", "webp", "tiff"]),
        ("media-libs", "media-libs/babl", ["lcms"]),
        ("media-libs", "media-libs/gegl", ["lcms", "cairo"]),
        ("media-gfx", "media-gfx/imagemagick", ["tiff", "jpeg"]),
        ("media-gfx", "virtual/imagemagick-tools", ["tiff", "jpeg"]),
        ("media-plugins", "media-plugins/calf", ["lv2"]),
        ("net-libs", "net-libs/ngtcp2", ["gnutls"]),
        ("net-libs", "net-libs/libwebsockets", ["client"]),
        ("net-wireless", "net-wireless/lorcon", ["python"]),
        ("net-fs", "net-fs/samba", ["client"]),
        ("net-dns", "net-dns/avahi", ["mdnsresponder-compat"]),
        ("app-text", "app-text/tesseract", ["jpeg", "webp", "png", "tiff"]),
        ("app-text", "app-text/poppler", ["cairo", "qt6"]),
        ("kde-frameworks", "kde-frameworks/sonnet", ["qml"]),
        ("kde-frameworks", "kde-frameworks/kconfig", ["qml"]),
        ("kde-frameworks", "kde-frameworks/purpose", ["qml"]),
        ("kde-frameworks", "kde-frameworks/prison", ["qml"]),
        ("sys-libs", "sys-libs/libcap", ["static-libs"]),
        ("sys-libs", "sys-libs/libsolv", ["conda"]),
        ("sys-libs", "sys-libs/libxcrypt", ["static-libs"]),
        ("sys-libs", "virtual/libcrypt", ["static-libs"]),
        ("x11-libs", "x11-libs/gdk-pixbuf", ["jpeg"]),
        ("wxgtk", "x11-libs/wxGTK", ["curl"]),
        ("x11-base", "x11-base/xwayland", ["libei"]),
    ]
    for rel, atom, tokens in rules:
        ensure_rule(pkguse, rel, atom, tokens, changed)

    # consolidate ZZZ: all entries now live in category files.
    zzz = pkguse / "zzz_autounmask"
    if zzz.exists():
        zzz.unlink()
        changed.append("removed package.use/zzz_autounmask (distributed into category files)")

    if changed:
        print("applied:")
        for c in changed:
            print("  -", c)
    else:
        print("nothing to do (already fixed)")


if __name__ == "__main__":
    main()
