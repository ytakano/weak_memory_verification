#!/usr/bin/env bash
if [ -z "${BASH_VERSION:-}" ]; then
    exec bash "$0" "$@"
fi

set -euo pipefail

run_ids=("$@")
slices=()
description="P2 verification"

if (( ${#run_ids[@]} == 0 )); then
    description="P2 local verification"
    for method in A1 A2 A3; do
        read -r run_id < /proc/sys/kernel/random/uuid
        run_ids+=("$run_id")
    done
fi
if (( ${#run_ids[@]} != 3 )); then
    printf 'Usage: %s [A1_UUID A2_UUID A3_UUID]\n' "$0" >&2
    exit 2
fi
for run_id in "${run_ids[@]}"; do
    if [[ ! $run_id =~ ^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$ ]]; then
        printf 'Invalid P2 run UUID\n' >&2
        exit 2
    fi
done
if [[ ${run_ids[0]} == "${run_ids[1]}" || ${run_ids[0]} == "${run_ids[2]}" || ${run_ids[1]} == "${run_ids[2]}" ]]; then
    printf 'Each slice requires a different run UUID\n' >&2
    exit 2
fi

rollback() {
    local status=$?
    if (( status == 0 || ${#slices[@]} == 0 )); then
        return
    fi

    sudo -n systemctl --system stop "${slices[@]}" || true
    local slice
    for slice in "${slices[@]}"; do
        sudo -n rm -f -- "/run/systemd/system/$slice" || true
    done
    sudo -n systemctl --system daemon-reload || true
}

sudo -v
trap rollback EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

for index in "${!run_ids[@]}"; do
    run_id=${run_ids[index]}
    method="A$((index + 1))"
    slice="wmvp2${run_id//-/}.slice"
    unit_file="/run/systemd/system/$slice"
    sudo -n test ! -e "$unit_file"
    sudo -n test ! -L "$unit_file"

    slices+=("$slice")

    sudo -n tee "$unit_file" >/dev/null <<EOF
[Unit]
Description=$description $method

[Slice]
MemoryAccounting=yes
CPUAccounting=yes
MemoryMax=8589934592
MemorySwapMax=0
EOF
done

sudo -n systemctl --system daemon-reload
sudo -n systemctl --system start "${slices[@]}"
systemctl --system show -p Id -p ActiveState -p ControlGroup -p MemoryMax -p MemorySwapMax "${slices[@]}"
printf 'WMV_P2_TOOL_TEST_SLICE_RUN_IDS=%s\n' "$(IFS=,; printf '%s' "${run_ids[*]}")"
