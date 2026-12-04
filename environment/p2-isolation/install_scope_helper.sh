#!/usr/bin/env bash
if [ -z "${BASH_VERSION:-}" ]; then
    exec bash "$0" "$@"
fi
set -euo pipefail

if (( EUID == 0 || $# == 0 )); then
    printf 'Run as the regular runner user: %s UUID [UUID ...]\n' "$0" >&2
    exit 2
fi

for run_id in "$@"; do
    if [[ ! $run_id =~ ^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$ ]]; then
        printf 'Invalid P2 run UUID\n' >&2
        exit 2
    fi
    systemctl --system is-active --quiet "wmvp2${run_id//-/}.slice"
done

script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
helper=/usr/local/libexec/wmv-p2-scope
sudoers="/etc/sudoers.d/wmv-p2-scope-$EUID"
pending=$(mktemp -d)
trap 'rm -f -- "$pending/sudoers" "$pending/uid" && rmdir -- "$pending"' EXIT

cat >"$pending/sudoers" <<EOF
Defaults!$helper env_keep += "LANG LC_ALL LC_CTYPE CODEX_HOME XDG_CONFIG_HOME XDG_DATA_HOME SSL_CERT_FILE SSL_CERT_DIR HTTP_PROXY HTTPS_PROXY NO_PROXY http_proxy https_proxy no_proxy"
#$EUID ALL=(root) NOPASSWD: $helper
EOF
printf '%s\n' "$EUID" >"$pending/uid"

sudo -v
sudo -n visudo -cf "$pending/sudoers"
sudo -n install -d -o root -g root -m 0755 /run/wmv-p2-scope
sudo -n mkdir -p /usr/local/libexec
sudo -n install -o root -g root -m 0755 "$script_dir/wmv-p2-scope" "$helper"
for run_id in "$@"; do
    sudo -n install -o root -g root -m 0644 "$pending/uid" "/run/wmv-p2-scope/$run_id"
done

sudo -n install -o root -g root -m 0440 "$pending/sudoers" "$sudoers"
printf 'P2 scope helper installed for %s run(s).\n' "$#"
