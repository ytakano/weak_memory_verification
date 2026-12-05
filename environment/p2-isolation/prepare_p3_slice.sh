#!/usr/bin/env bash
# Run on the Docker/systemd host as the regular runner operator.
set -euo pipefail

if (( EUID == 0 || $# != 2 )); then
    printf 'Run as the regular runner user: bash %s {preparation|analysis} UUID\n' "$0" >&2
    exit 2
fi
case "$1" in
    preparation) memory=17179869184 ;;
    analysis) memory=8589934592 ;;
    *) printf 'Invalid P3 phase\n' >&2; exit 2 ;;
esac
run_id=$2
if [[ ! $run_id =~ ^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$ ]]; then
    printf 'Invalid reserved run UUID\n' >&2
    exit 2
fi
slice="wmvp2${run_id//-/}.slice"
script_dir=$(cd -- "$(dirname -- "$0")" && pwd)

if ! systemctl --system is-active --quiet "$slice"; then
    sudo -v
    sudo -n systemctl --system start "$slice"
fi
group="/sys/fs/cgroup/$slice"
if [[ $(cat "$group/memory.max") != "$memory" || $(cat "$group/memory.swap.max") != 0 ]]; then
    grep -qx 'populated 0' "$group/cgroup.events"
    sudo -v
    sudo -n systemctl --system set-property --runtime "$slice" \
        "MemoryAccounting=yes" "CPUAccounting=yes" "MemoryMax=$memory" "MemorySwapMax=0"
fi
test "$(systemctl --system show -p MemoryMax --value "$slice")" = "$memory"
test "$(systemctl --system show -p MemorySwapMax --value "$slice")" = 0
test "$(cat "$group/memory.max")" = "$memory"
test "$(cat "$group/memory.swap.max")" = 0
authorization="/run/wmv-p2-scope/$run_id"
if [[ ! -x /usr/local/libexec/wmv-p2-scope || ! -r $authorization || $(<"$authorization") != "$EUID" ]]; then
    bash "$script_dir/install_scope_helper.sh" "$run_id"
fi
test "$(<"$authorization")" = "$EUID"
systemctl --system show -p Id -p ActiveState -p ControlGroup -p MemoryMax -p MemorySwapMax "$slice"
