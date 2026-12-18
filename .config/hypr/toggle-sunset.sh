#!/bin/bash
# Script to toggle hyprsunset between normal (identity) and warm mode (4500K)

STATE_FILE="/tmp/hyprsunset_state"

if [ -f "$STATE_FILE" ] && [ "$(cat "$STATE_FILE")" = "warm" ]; then
    hyprctl hyprsunset identity
    echo "normal" > "$STATE_FILE"
    notify-send -t 1500 -a "Hyprsunset" "Blue Light Filter" "Disabled (Normal Mode)"
else
    hyprctl hyprsunset temperature 4500
    echo "warm" > "$STATE_FILE"
    notify-send -t 1500 -a "Hyprsunset" "Blue Light Filter" "Enabled (4500K Warm Mode)"
fi
