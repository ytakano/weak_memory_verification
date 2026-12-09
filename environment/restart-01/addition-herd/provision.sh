#!/usr/bin/env bash
set -euo pipefail

if (( $# > 1 )); then
  printf 'Usage: bash %s [tool root]\n' "$0" >&2
  exit 2
fi

herd_repo=$(cd -- "$(dirname -- "$0")/../../.." && pwd)
herd_output=$(realpath -m "${1:-/tmp/wmv-restart-01-addition-tools}")/herd7
herd_stage=$(mktemp -d /tmp/wmv-herd7-7.54.XXXXXXXX)
printf 'herd7 build inputs and logs: %s\n' "$herd_stage"

if [[ -e "$herd_output" ]]; then
  printf 'The herd7 asset directory already exists: %s\n' "$herd_output" >&2
  exit 1
fi

herd_archive="$herd_stage/herdtools7-7.54.tar.gz"
curl --proto '=https' --fail --silent --show-error --location \
  https://codeload.github.com/herd/herdtools7/tar.gz/refs/tags/7.54 \
  --output "$herd_archive"
printf '%s  %s\n' b17eaf5b0bddc9a1dcb0c3b701280e4fedf803e2881dd0ffcaf4eeb113486d71 "$herd_archive" |
  sha256sum --check

mkdir "$herd_stage/build"
docker run --rm --pull=never --network bridge --cpus 1 \
  --mount "type=bind,src=$herd_stage,dst=/stage" \
  --env "HERD_BUILD_UID=$(id -u)" --env "HERD_BUILD_GID=$(id -g)" \
  sha256:602eb6fb314b5fafad376a32ab55194e535e533dec6552f82b70d7ac0e554b1c \
  /bin/sh -ec '
    apt-get update -qq
    DEBIAN_FRONTEND=noninteractive apt-get install -qy --no-install-recommends \
      ocaml-nox=4.14.1-1ubuntu1 ocaml-dune=3.14.0-1 build-essential=12.10ubuntu1
    dpkg-query -W ocaml ocaml-dune gcc libc6
    cd /stage/build
    exec setpriv --reuid="$HERD_BUILD_UID" --regid="$HERD_BUILD_GID" --clear-groups /bin/sh -ec '"'"'
      tar -xzf /stage/herdtools7-7.54.tar.gz
      cd herdtools7-7.54
      printf "(lang dune 1.0)\n" > dune-project
      printf "let version = \"7.54\"\nlet rev = \"dad7ad7a9be70bc4a5ab2a2b68190fb291c816df\"\nlet libdir = \"/tools/herd7/lib/\"\n" > Version.ml
      dune build --profile release -j 1 herd/herd.exe
      _build/default/herd/herd.exe -version
      ldd _build/default/herd/herd.exe
    '"'"'
  ' > "$herd_stage/build.log" 2>&1

herd_source="$herd_stage/build/herdtools7-7.54"
herd_lkmm="$herd_repo/runs/restart-01/distribution/R01-9e6d1c179698/source/kernel/tools/memory-model"
herd_bundle="$herd_stage/herd7"
mkdir -p "$herd_bundle/lib" "$herd_bundle/lkmm" "$(dirname "$herd_output")"
install -m 755 "$herd_source/_build/default/herd/herd.exe" "$herd_bundle/herd7"
cp -a "$herd_source/herd/libdir/." "$herd_bundle/lib/"
cp "$herd_lkmm"/{linux-kernel.cfg,linux-kernel.cat,linux-kernel.bell,linux-kernel.def,lock.cat} "$herd_bundle/lkmm/"
cp "$herd_source/LICENSE.txt" "$herd_bundle/LICENSE.txt"
mv -T "$herd_bundle" "$herd_output"
printf 'herd7 runtime assets: %s\n' "$herd_output"
