#!/usr/bin/env bash
# Prepare only the currently reserved new-generation verifier UUIDs on hx90.
set -euo pipefail

usage() {
    printf 'Usage: bash %s [--list] P3a [P3c]\n' "$0" >&2
}

list_only=false
if [[ ${1:-} == --list ]]; then
    list_only=true
    shift
fi
if (( EUID == 0 || $# == 0 )) || [[ $(hostname -s) != hx90 ]]; then
    usage
    exit 2
fi
script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
cd -- "$script_dir/../.."
pending=()
for stage in "$@"; do
    case "$stage" in
        P3a|P3c) ;;
        *) usage; exit 2 ;;
    esac
    rows=$(python3 -B -m runner.p3_rerun runs/p3-rerun-01 collect --stage "$stage" |
        jq --raw-output '.assignments[] | select(.method != "A0" and .state != "finished") |
            select(.run_id != null) | [.phase,.run_id] | @tsv')
    if [[ -n "$rows" ]]; then
        while IFS= read -r row; do
            pending+=("$row")
        done <<< "$rows"
    fi
done
if $list_only; then
    if (( ${#pending[@]} )); then
        printf '%s\n' "${pending[@]}"
    fi
    exit
fi
if (( ${#pending[@]} )); then
    sudo -v
fi
for row in "${pending[@]}"; do
    IFS=$'\t' read -r phase uuid <<< "$row"
    bash "$script_dir/prepare_p3_slice.sh" "$phase" "$uuid"
done
printf 'Verified %s reserved P3-rerun-01 verifier slices.\n' "${#pending[@]}"
