#!/bin/sh
# Sync the tracked /etc/portage snapshot in gentoo/portage/.
#
#   ./gentoo/portage-sync.sh pull        # live /etc/portage -> repo snapshot
#   sudo ./gentoo/portage-sync.sh push   # repo snapshot -> live /etc/portage
#
# Never touches secrets/state that live outside the config:
#   gnupg/, gnupg.bak/, savedconfig/, make.conf.backup, make.profile,
#   postsync.d/ and the one-shot rust-bin stage0 override.
set -eu
cd "$(dirname "$0")/.."
SNAP="gentoo/portage"
LIVE="/etc/portage"

set -- "$@"   # keep shellcheck happy
EXCLUDES="--exclude=gnupg/ --exclude=gnupg.bak/ --exclude=savedconfig/"
EXCLUDES="$EXCLUDES --exclude=make.profile --exclude=postsync.d/"
EXCLUDES="$EXCLUDES --exclude=make.conf.backup"
EXCLUDES="$EXCLUDES --exclude=env/rust-bin-stage0.conf --exclude=package.env/rust"

case "${1:-}" in
	pull)
		mkdir -p "$SNAP"
		# shellcheck disable=SC2086
		rsync -a --delete $EXCLUDES "$LIVE/" "$SNAP/"
		echo "snapshot updated in $SNAP"
		;;
	push)
		if [ "$(id -u)" != 0 ]; then
			echo "push needs root: sudo $0 push" >&2
			exit 1
		fi
		# shellcheck disable=SC2086
		rsync -a --delete $EXCLUDES "$SNAP/" "$LIVE/"
		echo "applied $SNAP to $LIVE"
		;;
	*)
		echo "usage: $0 pull|push" >&2
		exit 1
		;;
esac
