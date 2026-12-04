#!/bin/bash
set -u
stage=$(cd -- "$(dirname -- "$0")/.." && pwd)
image=sha256:dd335eaed04a987b6d55786c8bc83e108aeaa24edf59027d06bcb99cdad406c4
cmd=(docker run --rm --pull never --network none --read-only
     --security-opt no-new-privileges --cap-drop ALL --cgroupns private
     --user "$(id -u):$(id -g)" --tmpfs /tmp:rw,nosuid,nodev
     --mount "type=bind,src=$stage/replay/source.sha256,dst=/input/source.sha256,readonly"
     --mount "type=bind,src=$stage/replay/audit.v,dst=/input/audit.v,readonly"
     --mount "type=bind,src=$stage/replay/run.sh,dst=/input/run.sh,readonly"
     --mount "type=bind,src=$stage/work,dst=/work"
     --entrypoint /bin/bash "$image" /input/run.sh)
{
    printf 'COMMAND'
    printf ' %q' "${cmd[@]}"
    printf '\n'
    "${cmd[@]}"
    status=$?
    printf '\nDOCKER EXIT %s\n' "$status"
} > "$stage/replay/kernel.log" 2>&1
printf '%s\n' "$status" > "$stage/replay/exit"
exit "$status"
