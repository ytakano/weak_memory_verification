#!/bin/bash
set -u
export PATH=/artifact/_opam/bin:$PATH
export HOME=/work
export TMPDIR=/tmp
cd /artifact
run() {
    printf '\nCOMMAND'
    printf ' %q' "$@"
    printf '\n'
    "$@"
    local status=$?
    printf 'EXIT %s\n' "$status"
    return "$status"
}

run sha256sum -c --quiet /input/source.sha256 || exit $?
run sha256sum gpfsl-examples/smr/rcu/code.v || exit $?
run coqc --version || exit $?
run coqchk --version || exit $?
run ls -1 _opam/.opam-switch/packages || exit $?
coq_paths=(-Q orc11 orc11 -Q gpfsl gpfsl -Q gpfsl-examples gpfsl.examples)
run coqtop -batch "${coq_paths[@]}" -l /input/audit.v || exit $?
run coqchk -silent -o "${coq_paths[@]}" gpfsl.examples.smr.rcu.base_proof gpfsl.examples.smr.rcu.traversal_proof gpfsl.base_logic.adequacy
