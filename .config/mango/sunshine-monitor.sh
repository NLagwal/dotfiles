#!/bin/bash

# A simple daemon to monitor the sunshine process and manage virtual outputs in MangoWM.
# When Sunshine is running, it ensures a virtual output is created.
# When Sunshine is off, it destroys all virtual outputs.

WAS_RUNNING=0
STATE_FILE="/tmp/sunshine_monitored"

# Force cleanup of state file on startup to trigger initial state check
rm -f "$STATE_FILE"

while true; do
    if pgrep -x sunshine >/dev/null; then
        if [ $WAS_RUNNING -eq 0 ]; then
            mmsg dispatch create_virtual_output
            WAS_RUNNING=1
        fi
    else
        if [ $WAS_RUNNING -eq 1 ] || [ ! -f "$STATE_FILE" ]; then
            mmsg dispatch destroy_all_virtual_output
            WAS_RUNNING=0
            touch "$STATE_FILE"
        fi
    fi
    sleep 3
done
