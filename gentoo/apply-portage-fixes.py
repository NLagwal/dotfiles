#!/usr/bin/env python3
"""Correctness fixes for /etc/portage (contradictory/stale config).

Idempotent. Run as root:

    sudo python3 gentoo/apply-portage-fixes.py

Test against a copy first:

    python3 gentoo/apply-portage-fixes.py --root /tmp/portage-copy
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/etc/portage", type=Path)
    return ap.parse_args()


def write_if_changed(path: Path, text: str) -> bool:
    if not path.exists() or path.read_text() != text:
        path.write_text(text)
        return True
    return False


def drop_lines(path: Path, patterns: list[str]) -> bool:
    """Remove matching lines plus the comment block glued to their front."""
    if not path.exists():
        return False
    rx = [re.compile(p) for p in patterns]
    lines = path.read_text().splitlines(keepends=True)
    drop: set[int] = set()
    for i, ln in enumerate(lines):
        if not any(r.search(ln.rstrip("\n")) for r in rx):
            continue
        drop.add(i)
        j = i - 1
        while j >= 0 and lines[j].lstrip().startswith("#"):
            drop.add(j)
            j -= 1
    out = [ln for i, ln in enumerate(lines) if i not in drop]
    return write_if_changed(path, "".join(out))


def replace_line(path: Path, pattern: str, newline: str) -> bool:
    if not path.exists():
        return False
    rx = re.compile(pattern)
    lines = path.read_text().splitlines(keepends=True)
    hit = False
    for i, ln in enumerate(lines):
        if rx.search(ln.rstrip("\n")) and ln != newline + "\n":
            lines[i] = newline + "\n"
            hit = True
    if hit:
        path.write_text("".join(lines))
    return hit


def remove_if_empty(path: Path) -> None:
    if path.exists() and not path.read_text().strip():
        path.unlink()


def main() -> None:
    root = parse_args().root
    changed: list[str] = []

    def note(msg: str) -> None:
        changed.append(msg)

    # 1. env/buildpkg.conf replaced FEATURES (dropped sandbox etc.) -> append.
    f = root / "env/buildpkg.conf"
    want = 'FEATURES="${FEATURES} buildpkg"\n'
    if not f.exists() or f.read_text() != want:
        f.write_text(want)
        note("env/buildpkg.conf: FEATURES now appends instead of replacing")

    # 2. package.use/wayland-only contradicted global USE=X, xorg-stuff and
    #    zzz_autounmask (gtk -X, vulkan-loader -X, kwindowsystem -X).
    f = root / "package.use/wayland-only"
    if f.exists():
        f.unlink()
        note("removed package.use/wayland-only (conflicting -X rules)")

    # 3. dev-cpp/gtkmm: -X (package.use/dev-cpp) vs X (package.use/xorg-stuff).
    f = root / "package.use/xorg-stuff"
    if drop_lines(f, [r"^dev-cpp/gtkmm X$"]):
        note("package.use/xorg-stuff: dropped conflicting 'dev-cpp/gtkmm X' (keep -X)")
    remove_if_empty(f)

    # 4. media-gfx/gimp defined in two files -> merge into media-gfx, drop gimp file.
    f = root / "package.use/gimp"
    if f.exists():
        replace_line(
            root / "package.use/media-gfx",
            r"^media-gfx/gimp\b",
            "media-gfx/gimp aalib heif jpeg2k jpegxl lua mng udev webp -javascript",
        )
        f.unlink()
        note("package.use: merged media-gfx/gimp into package.use/media-gfx (-javascript)")

    # 5. media-video/pipewire defined in media + media-video -> one canonical line.
    f = root / "package.use/media"
    drop_lines(f, [r"^media-video/pipewire\b"])
    remove_if_empty(f)
    f = root / "package.use/media-video"
    pw = "media-video/pipewire extra ffmpeg gstreamer gsettings sound-server v4l\n"
    if replace_line(f, r"^media-video/pipewire\b", pw.rstrip("\n")):
        note("package.use: merged media-video/pipewire into package.use/media-video")
    elif f.exists() and "media-video/pipewire" not in f.read_text():
        f.write_text(f.read_text().rstrip("\n") + "\n" + pw)
        note("package.use: added media-video/pipewire to package.use/media-video")

    # 6. media-libs/mesa split across xorg-stuff / media-libs / zzz_autounmask.
    if replace_line(
        root / "package.use/media-libs",
        r"^media-libs/mesa\b",
        "media-libs/mesa intel X vaapi",
    ):
        note("package.use: merged media-libs/mesa flags (intel X vaapi) into package.use/media-libs")
    drop_lines(root / "package.use/xorg-stuff", [r"^media-libs/mesa X$"])
    drop_lines(root / "package.use/zzz_autounmask", [r"^media-libs/mesa vaapi$"])

    # 7. Redundant version-pinned qtbase lines (unversioned rule lives in dev-qt).
    if drop_lines(
        root / "package.use/zzz_autounmask",
        [
            r"^>=dev-qt/qtbase-6\.11\.1 icu$",
            r"^>=dev-qt/qtbase-6\.11\.1 libproxy$",
        ],
    ):
        note("package.use/zzz_autounmask: dropped duplicate version-pinned qtbase lines")

    # 8. Stale python3_11 pinnings (PYTHON_TARGETS is python3_13 only).
    net_misc = root / "package.use/net-misc"
    if net_misc.exists():
        changed_nm = drop_lines(
            net_misc,
            [
                r"^>=dev-python/argcomplete-.*python_targets_python3_11$",
                r"^>=dev-python/libvirt-python-.*python_targets_python3_11$",
            ],
        )
        changed_nm |= replace_line(
            net_misc,
            r"^>=net-firewall/nftables-1\.1\.3 .*python_targets_python3_11",
            "net-firewall/nftables json python xtables",
        )
        if changed_nm:
            note("package.use/net-misc: removed stale python_targets_python3_11 entries")

    net_p2p = root / "package.use/net-p2p"
    if net_p2p.exists():
        lines = net_p2p.read_text().splitlines(True)
        drop: set[int] = set()
        for i, ln in enumerate(lines):
            bare = ln.rstrip("\n")
            if re.match(r"^>=dev-libs/boost-1\.88\.0-r1\b", bare) or "python_targets_python3_11" in bare:
                drop.add(i)
                j = i - 1
                while j >= 0 and lines[j].lstrip().startswith("#"):
                    drop.add(j)
                    j -= 1
        out = [ln for i, ln in enumerate(lines) if i not in drop]
        if not any(re.match(r"^dev-libs/boost\b", ln) for ln in out):
            out.insert(0, "dev-libs/boost python icu\n")
        if write_if_changed(net_p2p, "".join(out)):
            note("package.use/net-p2p: removed stale python_targets_python3_11, merged boost flags")

    # Catch any remaining python3_11 references elsewhere in package.use.
    for f in (root / "package.use").glob("*"):
        if f.is_file() and "python_targets_python3_11" in f.read_text():
            lines = [
                ln
                for ln in f.read_text().splitlines(True)
                if "python_targets_python3_11" not in ln
                and not (ln.lstrip().startswith("#") and "python3_11" in ln)
            ]
            if write_if_changed(f, "".join(lines)):
                note(f"package.use/{f.name}: stripped remaining python3_11 references")

    # 9. VIDEO_CARDS: package.use/00video_cards overrode make.conf and dropped
    #    'intel' (needed by libva-intel-driver). Unify in make.conf.
    f = root / "package.use/00video_cards"
    if f.exists():
        f.unlink()
        note("removed package.use/00video_cards (overrode make.conf VIDEO_CARDS)")
    mc = root / "make.conf"
    if (
        mc.exists()
        and re.search(r'^VIDEO_CARDS="[^"]*"', mc.read_text(), re.M)
        and write_if_changed(
            mc,
            re.sub(
                r'^VIDEO_CARDS="[^"]*"',
                'VIDEO_CARDS="nvidia i915 intel"',
                mc.read_text(),
                flags=re.M,
            ),
        )
    ):
        note('make.conf: VIDEO_CARDS="nvidia i915 intel"')

    # 10. Empty/dead rule files portage ignores anyway.
    dead = [
        "package.use/www-apps",
        "package.use/krashde",
        "package.use/misc",
        "package.use/sci-libs",
        "package.use/sys-libs",
        "package.use/x11-libs",
        "package.mask/krashde",
        "package.mask/init",
        "package.mask/steam",
        "package.mask/zzz_autounmask",
        "package.unmask/sys-firmware",
        "package.unmask/sys-libs",
        "package.unmask/zzz_autounmask",
        "package.accept_keywords/gui-wm",
        "package.env/zzz_autounmask",
    ]
    for rel in dead:
        f = root / rel
        if f.exists() and not f.read_text().strip():
            f.unlink()
            note(f"removed empty {rel}")

    # 11. package.unmask/openresolv cancelled package.mask/fopenrc (which masks
    #     sysvinit + openresolv). Keep the mask, drop the contradictory unmask.
    f = root / "package.unmask/openresolv"
    if f.exists():
        f.unlink()
        note("removed package.unmask/openresolv (contradicted package.mask/fopenrc)")

    # 12. Stale backup of repos.conf (references deleted overlays).
    f = root / "repos.conf/eselect-repo.conf~"
    if f.exists():
        f.unlink()
        note("removed repos.conf/eselect-repo.conf~ backup")

    # 13. User patch: descriptive name instead of 'some.patch'.
    pdir = root / "patches/gui-libs/hyprland-qtutils-0.1.4"
    old, new = pdir / "some.patch", pdir / "waylandclientprivate.patch"
    if old.exists() and not new.exists():
        old.rename(new)
        note("renamed patches/.../some.patch -> waylandclientprivate.patch")

    # 14. Stale savedconfig snapshot for the previous linux-firmware.
    f = root / "savedconfig/sys-kernel/linux-firmware-20250627"
    if f.exists():
        f.unlink()
        note("removed stale savedconfig/sys-kernel/linux-firmware-20250627")

    # 15. sunshine-cuda.conf: hardcoded gcc-14 path; document the pin.
    f = root / "env/sunshine-cuda.conf"
    if f.exists():
        text = f.read_text()
        hdr = "# NOTE: pinned to GCC 14 (sys-devel/gcc:14 is in @world) because the\n# CUDA toolchain rejects newer GCC. Update both paths together.\n"
        if not text.startswith("# NOTE: pinned to GCC 14"):
            f.write_text(hdr + text)
            note("env/sunshine-cuda.conf: documented gcc-14 pin")

    # 16. Stale lock file left in the gnupg backup directory.
    for f in (root / "gnupg.bak").glob(".#lk*"):
        f.unlink()
        note(f"removed stale lock file {f.relative_to(root)}")

    if changed:
        print("applied:")
        for c in changed:
            print("  -", c)
    else:
        print("nothing to do (already fixed)")


if __name__ == "__main__":
    main()
