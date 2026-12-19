#!/bin/sh
# Builds the static hook executable in the pinned Rust image (musl, statically linked) and prints its SHA-256.
# Usage: build.sh <output path>    (run on the host; needs Docker and network access to crates.io)
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=$1
image=rust@sha256:68c96a48cf7f805dc474b7f73379b03b79753d9894bf35d2fbdfa5c59b06e8b0  # rust:1-alpine, rustc 1.100.1
scratch=$(mktemp -d)
cp -r "$here/Cargo.toml" "$here/src" "$scratch/"
[ -f "$here/Cargo.lock" ] && cp "$here/Cargo.lock" "$scratch/"
docker run --rm --user "$(id -u):$(id -g)" -e CARGO_HOME=/build/.cargo -v "$scratch:/build" -w /build "$image" \
  cargo build --release --locked --target x86_64-unknown-linux-musl 2>/dev/null \
  || docker run --rm --user "$(id -u):$(id -g)" -e CARGO_HOME=/build/.cargo -v "$scratch:/build" -w /build "$image" \
  cargo build --release --target x86_64-unknown-linux-musl
[ -f "$here/Cargo.lock" ] || cp "$scratch/Cargo.lock" "$here/Cargo.lock"
install -m 0555 "$scratch/target/x86_64-unknown-linux-musl/release/wmv-bash-foreground-timeout" "$out"
rm -rf "$scratch"
sha256sum "$out"
