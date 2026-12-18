# My Dotfiles

my personal gentoo setup: zshrc, app configs, scripts and portage config

## what's here

- `.zshrc` - my zsh setup (aliases, prompt, completion, etc)
- `.config/` - configs for the stuff I run:
  - wm/compositor: hypr, niri, mango, picom, sxhkd
  - bars/menus: waybar, mangobar, rofi, wlogout, dunst
  - terminals: foot, alacritty, kitty
  - misc: mpd, btop, pipewire, gtk-3.0, gtk-4.0, MangoHud, pavucontrol
- `bin/` - my scripts
  - `gpu-switch.sh` - switch rtx 4070 between nvidia driver and vfio passthrough
- `gentoo/portage/` - copy of my `/etc/portage` (make.conf, package.use, package.env, env, repos.conf, patches, profile)
- `gentoo/portage-sync.sh` - syncs `/etc/portage` with the copy in here

## portage sync

```sh
./gentoo/portage-sync.sh pull        # /etc/portage -> gentoo/portage
sudo ./gentoo/portage-sync.sh push   # gentoo/portage -> /etc/portage
```

gnupg/ and savedconfig/ are skipped on purpose
