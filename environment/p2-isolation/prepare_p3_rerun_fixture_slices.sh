#!/usr/bin/env bash
# Run as the normal experiment operator on hx90. sudo is used by the slice helper.
set -euo pipefail

[[ $(hostname -s) == hx90 ]]
script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
while read -r phase uuid; do
    bash "$script_dir/prepare_p3_slice.sh" "$phase" "$uuid"
done <<'SLICES'
preparation 3a9f6d3a-6103-499f-aa8b-056419012c57
preparation c8afe266-b3fc-4807-b464-bf15ad3bee96
preparation ccacf8a6-983f-4893-8653-2dd530667bfe
analysis 18e9a5e9-d5f4-4d3f-8751-979806887b50
analysis 7d45b48d-41e2-4b07-92c7-676069295b40
analysis 75463ecf-c054-4a67-a860-6c31cb4ecc49
SLICES
printf 'Verified six P3-rerun-01 public fixture slices.\n'
