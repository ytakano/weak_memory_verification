#!/usr/bin/env bash
# Run on hx90 as the regular runner operator.
set -euo pipefail

if [[ $(hostname -s) != hx90 || $EUID == 0 || $# != 0 ]]; then
    printf 'Run on hx90 as the regular runner user: bash %s\n' "$0" >&2
    exit 2
fi
repo=$(cd -- "$(dirname -- "$0")/../.." && pwd)
cd "$repo"
reservation_file=$(mktemp /tmp/wmv-p4-reservations.XXXXXX)
trap 'rm -f -- "$reservation_file"' EXIT
python3 -B -m runner.p4_run runs/p4 collect > "$reservation_file"
pending=$(python3 -B - "$reservation_file" <<'PY'
import json
import sys

with open(sys.argv[1]) as source:
    rows = json.load(source)["assignments"]
if len(rows) != 160:
    raise SystemExit("P4 reservations are incomplete")
for row in rows:
    if row["state"] in ("reserved", "waiting_quota", "waiting_launch_slot", "accepted") and "-A0-" not in row["assignment_id"]:
        print(row["run_id"])
PY
)

# Dedicated A1, A2 and A3 published fixture runs, in that order.
fixtures=(
    d7970397-fec6-4b9f-8768-6cb82b62b28a
    5477a980-f1c3-4c08-b62c-b2e1531e672e
    070c91b7-7381-4d28-a61f-0d1434b2dc9a
)
sudo -v
for run_id in "${fixtures[@]}"; do
    bash environment/p2-isolation/prepare_p3_slice.sh preparation "$run_id"
done
prepared=0
while IFS= read -r run_id; do
    [[ -n $run_id ]] || continue
    bash environment/p2-isolation/prepare_p3_slice.sh preparation "$run_id"
    prepared=$((prepared + 1))
done <<< "$pending"
printf 'Verified %s public fixture slices and %s pending P4 verifier slices.\n' "${#fixtures[@]}" "$prepared"
