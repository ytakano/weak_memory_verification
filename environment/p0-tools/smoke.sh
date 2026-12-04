#!/usr/bin/env bash
set -euo pipefail
ulimit -c 0

if [[ $# != 3 ]]; then
    echo "Usage: $0 {loom|miri|genmc-c|genmc-rust|dartagnan} TOOL_ROOT NEW_OUTPUT_DIR" >&2
    exit 2
fi
mode=$1
tools_root=$(realpath "$2")
mkdir "$3"
output=$(realpath "$3")
repo=$(cd "$(dirname "$0")/../.." && pwd)
suite="$repo/benchmark/public/memory-model"
export LC_ALL=C
unset P0_MM_CASE P0_MM_ACTIVE
export TMPDIR="$output/tmp"
mkdir "$TMPDIR"

run() {
    local id=$1
    shift
    local status=0
    {
        printf '$'
        printf ' %q' "$@"
        printf '\n'
        /usr/bin/time -f 'wall_sec=%e user_cpu_sec=%U system_cpu_sec=%S max_rss_kib=%M' \
            timeout 60s "$@" || status=$?
        printf '\nexit_code=%s\n' "$status"
    } > "$output/$id.log" 2>&1
}

run_case() {
    local number=$1
    local id=$2
    local probe=$3
    local bound=${4:-1}
    local extra=()
    case "$mode" in
        loom)
            [[ $probe == active ]] && extra=(active)
            run "$id" "$tools_root/loom-target/debug/litmus" "$number" "${extra[@]}"
            ;;
        miri)
            local case_env=("P0_MM_CASE=$number")
            [[ $probe == active ]] && case_env+=(P0_MM_ACTIVE=1)
            [[ $probe == spurious || $probe == spurious-trace ]] && extra+=(-Zmiri-genmc-weak-cas-spurious-failures)
            [[ $probe == trace || $probe == spurious-trace ]] && extra+=(-Zmiri-genmc-log=debug2)
            [[ $probe == sc ]] && extra=(-Zmiri-disable-weak-memory-emulation)
            run "$id" env "${case_env[@]}" LD_LIBRARY_PATH="$tools_root/miri-toolchain/lib:$tools_root/miri-toolchain/lib/rustlib/x86_64-unknown-linux-gnu/lib" \
                "$tools_root/miri-target/debug/miri" --sysroot "$tools_root/miri-sysroot" --edition=2021 --cfg p0_miri \
                -Zmiri-disable-stacked-borrows -Zmiri-genmc -Zmiri-genmc-verbose -Zmiri-genmc-print-genmc-output -Zmiri-genmc-print-exec-graphs=all \
                "${extra[@]}" "$suite/rust/litmus.rs"
            ;;
        genmc-c)
            [[ $probe == active ]] && extra=(-DPROBE_ACTIVE)
            run "$id" "$genmc" --rc11 --disable-mm-detector --disable-spin-assume --dump-error-graph="$output/$id.dot" \
                --output-llvm-after="$output/$id.ll" -- -std=c11 "-DCASE=$number" "${extra[@]}" "$suite/litmus.c"
            ;;
        genmc-rust)
            local case_env=("P0_MM_CASE=$number")
            [[ $probe == active ]] && case_env+=(P0_MM_ACTIVE=1)
            run "$id" env "${case_env[@]}" "RUSTC=$p0_rustc" "$genmc" --rc11 --disable-mm-detector --disable-spin-assume \
                --dump-error-graph="$output/$id.dot" --output-llvm-after="$output/$id.ll" -- --edition=2021 "$suite/rust/litmus.rs"
            ;;
        dartagnan)
            [[ $probe == active ]] && extra=(-DPROBE_ACTIVE)
            clang-18 -std=c11 -O0 -g -S -emit-llvm -fno-discard-value-names "-DCASE=$number" "${extra[@]}" "$suite/litmus.c" -o "$output/$id.ll"
            run "$id" env "DAT3M_OUTPUT=$output/$id-output" logLevel=INFO \
                "$tools_root/jdk/bin/java" -jar "$jar" "$cat" --target=c11 --bound="$bound" --bound.save="$output/$id-bounds.csv" --solver=z3 --method=eager \
                --property=program_spec,cat_spec,termination --witness=dot "$output/$id.ll"
            ;;
    esac
}

cd "$output"
case "$mode" in
    loom)
        while IFS= read -r name; do unset "$name"; done < <(compgen -v LOOM_ || true)
        export LOOM_CHECKPOINT_INTERVAL=20000 LOOM_MAX_BRANCHES=1000
        CARGO_TARGET_DIR="$tools_root/loom-target" cargo +stable build --locked --features loom --manifest-path "$suite/rust/Cargo.toml" > "$output/build.log" 2>&1
        ;;
    genmc-c|genmc-rust)
        llvm_root="$tools_root/apt-root/usr/lib"
        export LD_LIBRARY_PATH="$llvm_root/x86_64-linux-gnu:$llvm_root/llvm-19/lib"
        genmc="$tools_root/genmc-build/bin/genmc"
        if [[ $mode == genmc-rust ]]; then
            p0_rustc=$(rustup which --toolchain nightly-2024-12-02 rustc)
            export PATH="$(dirname "$p0_rustc"):$PATH"
        fi
        ;;
    dartagnan)
        export DAT3M_HOME="$tools_root/dat3m"
        jar="$DAT3M_HOME/dartagnan/target/dartagnan.jar"
        cat="$DAT3M_HOME/cat/rc11.cat"
        export LD_LIBRARY_PATH="$DAT3M_HOME/dartagnan/target/libs"
        ;;
    miri) ;;
    *) echo "unknown tool: $mode" >&2; exit 2 ;;
esac

for case_id in 01 02 03 04 05 06 07 08A 08B 09 10 11 12; do
    case "$case_id" in
        08A) number=81 ;;
        08B) number=82 ;;
        *) number=$((10#$case_id)) ;;
    esac
    run_case "$number" "MM$case_id" primary
    case "$case_id" in
        01|05|06|07|09|10|12) run_case "$number" "MM$case_id-active" active ;;
    esac
done

case "$mode" in
    miri)
        run_case 11 MM11-spurious spurious
        run_case 2 MM02-sc sc
        run_case 2 MM02-trace trace
        run_case 11 MM11-spurious-trace spurious-trace
        ;;
    loom)
        LOOM_MAX_PERMUTATIONS=2 LOOM_CHECKPOINT_INTERVAL=1 run_case 3 MM03-cap primary
        LOOM_MAX_PERMUTATIONS=2 LOOM_CHECKPOINT_INTERVAL=20000 run_case 3 MM03-cap-default-interval primary
        LOOM_MAX_DURATION=0 LOOM_CHECKPOINT_INTERVAL=1 run_case 2 MM02-duration primary
        LOOM_MAX_PREEMPTIONS=0 run_case 3 MM03-preemptions primary
        LOOM_MAX_BRANCHES=1 run_case 2 MM02-branches primary
        ;;
    dartagnan)
        run_case 90 MM90-bound1 primary 1
        run_case 90 MM90-bound4 primary 4
        run_case 91 MM91-bound1 primary 1
        run_case 91 MM91-bound4 primary 4
        P0_MM_CASE=2 rustc +nightly-2024-12-02 --edition=2021 --emit=llvm-ir -Copt-level=1 -Cpanic=abort \
            "$suite/rust/litmus.rs" -o "$output/MM02-rust.ll" > "$output/MM02-rust-compile.log" 2>&1
        run MM02-rust env "DAT3M_OUTPUT=$output/MM02-rust-output" \
            "$tools_root/jdk/bin/java" -jar "$jar" "$cat" --target=c11 --bound=1 --solver=z3 "$output/MM02-rust.ll"
        ;;
esac
