#!/bin/sh
set -eu

source=$1
depth=$2
compiler=$3

set -x
/tools/spin/spin -a "-P$compiler -E -x c" "$source"
"$compiler" --ld-path=/tools/spin/ld.lld -O2 -DNOREDUCE -o pan pan.c
./pan -V
pan_status=0
./pan -a "-m$depth" -twmv.trail >pan.log 2>&1 || pan_status=$?
cat pan.log
set +x

if grep -Eq 'pan:[0-9]+: (assertion violated|acceptance cycle|invalid end state)' pan.log; then
    result=violation
elif grep -qi 'max search depth too small' pan.log; then
    result=depth_cutoff
elif [ "$pan_status" -eq 0 ] && grep -Eq 'errors:[[:space:]]+0([[:space:]]|$)' pan.log &&
    grep -q 'Full statespace search' pan.log &&
    ! grep -Eiq 'search not completed|out of memory|VECTORSZ.*too small' pan.log; then
    result=complete
else
    result=incomplete
fi
printf 'wmv_result: %s\n' "$result" | tee result.txt

for trail in ./*.wmv.trail; do
    [ -f "$trail" ] || continue
    set -x
    replay_status=0
    ./pan -r "$trail" >trail-replay.log 2>&1 || replay_status=$?
    printf '%s\n' "$replay_status" >trail-replay-status.txt
    set +x
    break
done
exit "$pan_status"
