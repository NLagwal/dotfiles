# Dotfiles

Personal configs for Gentoo Linux (systemd, Wayland + X11).

## Layout

- `.zshrc` — zsh config (sources `~/.config/zsh/secrets.zsh`, untracked)
- `.config/` — `foot`, `picom`, `sxhkd`, `pipewire/pipewire.conf.d`, `mpd`, `btop`
- `.gitignore` — excludes runtime state (`*.log`, `*.bak`, mpd database, secrets)
- `gentoo/` — Gentoo specifics that live outside `$HOME`:
  - `apply-portage-fixes.py` — correctness pass for `/etc/portage`
  - `apply-portage-specificity.py` — performance / specificity pass for `/etc/portage`

## Install

Symlink the tracked files into place (or use GNU stow):

```sh
ln -sf "$PWD/.zshrc" ~/.zshrc
ln -sf "$PWD/.config/"* ~/.config/
```

## Secrets

`~/.config/zsh/secrets.zsh` (mode 600) holds API keys and is sourced by
`~/.zshrc`; it is git-ignored and must never be committed.

## Gentoo `/etc/portage`

The scripts under `gentoo/` are idempotent and take `--root` for dry runs/copies:

```sh
sudo python3 gentoo/apply-portage-fixes.py
sudo python3 gentoo/apply-portage-specificity.py
```

Key choices: `~amd64` edge keywords kept; `ACCEPT_LICENSE="*"`;
`QEMU_SOFTMMU_TARGETS="arm x86_64 sparc"`; `VIDEO_CARDS="nvidia i915 intel"`;
`FEATURES` includes `ccache` (15G, `/var/cache/ccache`), `getbinpkg`,
`binpkg-request-signature`; `EMERGE_DEFAULT_OPTS` has `--jobs=2 --load-average=20
--with-bdeps=n`; heavy packages pinned to `vlow/low-mem.conf` in `package.env`.
