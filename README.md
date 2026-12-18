# Dotfiles

Personal configs for Gentoo Linux (systemd, Wayland + X11).

## Layout

- `.zshrc` — zsh config (sources `~/.config/zsh/secrets.zsh`, untracked)
- `bin/` — helper scripts (`gpu-switch.sh`: NVIDIA ↔ VFIO passthrough switch,
  root only, hardcoded for the RTX 4070 Mobile at `0000:01:00.0/.1`)
- `.config/` — app/WM configs: `foot`, `alacritty`, `kitty`, `picom`, `sxhkd`,
  `pipewire/pipewire.conf.d`, `mpd`, `btop`, `dunst`, `environment.d`,
  `gtk-3.0`, `gtk-4.0`, `hypr`, `niri`, `mango`, `mangobar`, `waybar`, `rofi`,
  `wlogout`, `MangoHud`, `pavucontrol.ini`
- `gentoo/` — Gentoo specifics that live outside `$HOME`:
  - `portage/` — snapshot of `/etc/portage` (make.conf, package.*, env/,
    package.env/, repos.conf, patches/, profile/). Excludes secrets/state
    (`gnupg/`, `savedconfig/`), backups and the temporary rust-bin stage0
    override.
  - `portage-sync.sh pull|push` — refresh snapshot from live (`pull`) or
    apply it back (`sudo ... push`); excludes are built in.
  - `apply-portage-fixes.py` — correctness pass for `/etc/portage`
  - `apply-portage-specificity.py` — performance / specificity pass

Not tracked here: `~/.config/nvim` (its own git repo), `~/.config/dms`
(generated), backup files.

## Install

Symlink the tracked files into place (or use GNU stow):

```sh
ln -sf "$PWD/.zshrc" ~/.zshrc
cp -a .config/. ~/.config/
mkdir -p ~/bin && ln -sf "$PWD/bin/"* ~/bin/
```

## Secrets

`~/.config/zsh/secrets.zsh` (mode 600) holds API keys and is sourced by
`~/.zshrc`; it is git-ignored and must never be committed. Same for
`/etc/portage/gnupg/` — never synced into `gentoo/portage/`.

## Gentoo `/etc/portage`

The scripts under `gentoo/` are idempotent and take `--root` for dry runs/copies:

```sh
sudo python3 gentoo/apply-portage-fixes.py
sudo python3 gentoo/apply-portage-specificity.py
./gentoo/portage-sync.sh pull      # capture current /etc/portage into repo
sudo ./gentoo/portage-sync.sh push # restore snapshot back to /etc/portage
```

Key choices: `~amd64` edge keywords kept; `ACCEPT_LICENSE="*"`;
`QEMU_SOFTMMU_TARGETS="arm x86_64 sparc"`; `VIDEO_CARDS="nvidia intel"`;
`FEATURES` includes `ccache` (15G, `/var/cache/ccache`), `getbinpkg`,
`binpkg-request-signature`; `EMERGE_DEFAULT_OPTS` has `--with-bdeps=n`;
heavy packages pinned to `vlow/low-mem.conf` in `package.env`.
Temporary: `package.mask/libdisplay-info` (niri in guru still pins
`<libdisplay-info-0.4.0`) — drop it once niri allows 0.4.
