#!/usr/bin/env bash
# Run as the regular runner user on the Docker/systemd host.
set -euo pipefail

usage() {
    printf 'Usage: bash %s [--list] [--skill-manifest FILE] [CONTROL_ROOT ASSIGNMENT_MANIFEST]\n' "$0"
}

list_only=false
if [[ ${1:-} == --list ]]; then
    list_only=true
    shift
fi
skill_args=()
if [[ ${1:-} == --skill-manifest ]]; then
    if (( $# < 2 )); then
        usage >&2
        exit 2
    fi
    skill_args=(--skill-manifest "$2")
    shift 2
fi
if (( EUID == 0 || ($# != 0 && $# != 2) )); then
    usage >&2
    exit 2
fi
control=${1:-runs/p3/P3a}
manifest=${2:-protocol/p3/P3a-assignments.json}
script_dir=$(cd -- "$(dirname -- "$0")" && pwd)

reservations=$(python3 -B -m runner.p3_run "$control" collect --manifest "$manifest" "${skill_args[@]}" |
    jq --exit-status --raw-output --slurpfile plan "$manifest" '
        (INDEX(.assignments[]; .assignment_id)) as $reserved |
        [$plan[0].assignments[] | select(.method != "A0") as $assignment |
         $reserved[$assignment.assignment_id] as $run |
         select($run.state | startswith("waiting") or . == "accepted") |
         if $run.run_id == null then error("Missing reserved run ID")
         else [$assignment.phase, $run.run_id] | @tsv end] |
        join("\n")')

if "$list_only"; then
    printf '%s\n' "$reservations"
    exit
fi
if [[ -z $reservations ]]; then
    printf 'No pending P3 verifier slices.\n'
    exit
fi

sudo -v
completed=0
while IFS=$'\t' read -r phase run_id; do
    bash "$script_dir/prepare_p3_slice.sh" "$phase" "$run_id"
    completed=$((completed + 1))
done <<<"$reservations"
printf 'Verified %s P3 verifier slices and scope registrations.\n' "$completed"
