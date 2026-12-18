#!/usr/bin/env bash
#
# Dynamic GPU Driver Switcher for VFIO Passthrough
# target: RTX 4070 Mobile (01:00.0 & 01:00.1)

set -euo pipefail

GPU_PCI="0000:01:00.0"
AUDIO_PCI="0000:01:00.1"

GPU_ID="10de 2860"
AUDIO_ID="10de 22bd"

if [[ $EUID -ne 0 ]]; then
   echo "Error: This script must be run as root (use sudo)." >&2
   exit 1
fi

get_driver() {
    local dev_path="/sys/bus/pci/devices/$1/driver"
    if [[ -L "$dev_path" ]]; then
        basename "$(readlink -f "$dev_path")"
    else
        echo "none"
    fi
}

status() {
    echo "=========================================="
    echo "         GPU Passthrough Status          "
    echo "=========================================="
    echo "GPU   ($GPU_PCI)    Driver: $(get_driver "$GPU_PCI")"
    echo "Audio ($AUDIO_PCI) Driver: $(get_driver "$AUDIO_PCI")"
    echo "=========================================="
}

unbind_device() {
    local dev="$1"
    local driver
    driver=$(get_driver "$dev")

    if [[ "$driver" != "none" ]]; then
        echo "Unbinding $dev from $driver..."
        echo "$dev" > "/sys/bus/pci/devices/$dev/driver/unbind" 2>/dev/null || true
    fi
}

bind_vfio() {
    echo "--> Switching GPU to VFIO (Host -> VM setup)..."

    # Stop nvidia services first so they don't hold the driver
    systemctl stop nvidia-powerd nvidia-persistenced 2>/dev/null || true

    # 1. Unbind active drivers
    unbind_device "$GPU_PCI"
    unbind_device "$AUDIO_PCI"

    # 2. Ensure vfio-pci module is loaded
    modprobe vfio-pci

    # 3. Add IDs to vfio-pci dynamically
    echo "$GPU_ID" > /sys/bus/pci/drivers/vfio-pci/new_id 2>/dev/null || true
    echo "$AUDIO_ID" > /sys/bus/pci/drivers/vfio-pci/new_id 2>/dev/null || true

    # 4. Explicitly bind if auto-bind didn't catch it
    if [[ "$(get_driver "$GPU_PCI")" != "vfio-pci" ]]; then
        echo "$GPU_PCI" > /sys/bus/pci/drivers/vfio-pci/bind 2>/dev/null || true
    fi
    if [[ "$(get_driver "$AUDIO_PCI")" != "vfio-pci" ]]; then
        echo "$AUDIO_PCI" > /sys/bus/pci/drivers/vfio-pci/bind 2>/dev/null || true
    fi

    echo "Done."
    status
}

bind_nvidia() {
    echo "--> Switching GPU to NVIDIA (VM -> Host setup)..."

    if pgrep -f "qemu.*$GPU_PCI" > /dev/null; then
        echo "Error: A QEMU process is still holding the GPU!" >&2
        exit 1
    fi

    # 1. Unbind from VFIO
    unbind_device "$GPU_PCI"
    unbind_device "$AUDIO_PCI"

    # 2. Remove IDs from vfio-pci to avoid re-binding traps
    echo "$GPU_ID" > /sys/bus/pci/drivers/vfio-pci/remove_id 2>/dev/null || true
    echo "$AUDIO_ID" > /sys/bus/pci/drivers/vfio-pci/remove_id 2>/dev/null || true

    # 3. Ensure PCI device is forced awake before driver attachment
    echo "on" > "/sys/bus/pci/devices/$GPU_PCI/power/control" 2>/dev/null || true
    echo "on" > "/sys/bus/pci/devices/$AUDIO_PCI/power/control" 2>/dev/null || true

    # 4. Load Host Modules
    modprobe nvidia
    modprobe nvidia_drm
    modprobe nvidia_modeset
    modprobe nvidia_uvm 2>/dev/null || true
    modprobe snd_hda_intel

    # 5. Bind devices
    echo "$GPU_PCI" > /sys/bus/pci/drivers/nvidia/bind 2>/dev/null || true
    echo "$AUDIO_PCI" > /sys/bus/pci/drivers/snd_hda_intel/bind 2>/dev/null || true

    # 6. Enable Persistence Mode and start power daemons
    nvidia-smi -pm 1 2>/dev/null || true
    systemctl restart nvidia-persistenced 2>/dev/null || true
    systemctl restart nvidia-powerd 2>/dev/null || true

    echo "Done."
    status
}

case "${1:-}" in
    vfio)
        bind_vfio
        ;;
    nvidia)
        bind_nvidia
        ;;
    status)
        status
        ;;
    *)
        echo "Usage: $0 {vfio|nvidia|status}"
        exit 1
        ;;
esac
