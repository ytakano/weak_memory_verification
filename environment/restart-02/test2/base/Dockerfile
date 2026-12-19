# Base image of the restart-02 test2 sandbox (arm vanilla): Ubuntu 24.04 with general development tools only.
# No verifier, no Miri, no nightly Rust toolchain. Built by runner.restart_02_test2_images from the local
# ubuntu:24.04 image; the registration freezes the resulting image ID and its package inventory.
FROM ubuntu:24.04

ARG DEBIAN_FRONTEND=noninteractive
ARG RUST_VERSION=1.99.1

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       build-essential gcc g++ clang lld gdb make cmake ninja-build autoconf automake libtool pkg-config m4 \
       git curl wget ca-certificates gnupg python3 python3-pip python3-venv python3-dev \
       sudo unzip zip xz-utils zstd bzip2 file less nano vim-tiny jq procps psmisc strace time bc patch \
       libssl-dev zlib1g-dev locales tzdata \
    && rm -rf /var/lib/apt/lists/*

# The trial user has the operator's uid so that the work area on the host stays readable; sudo needs no password.
RUN userdel --remove ubuntu 2>/dev/null; groupdel ubuntu 2>/dev/null; \
    groupadd --gid 1000 agent && useradd --uid 1000 --gid 1000 --create-home --shell /bin/bash agent \
    && printf 'agent ALL=(ALL) NOPASSWD:ALL\nDefaults env_keep += "http_proxy https_proxy HTTP_PROXY HTTPS_PROXY no_proxy NO_PROXY SSL_CERT_FILE SSL_CERT_DIR REQUESTS_CA_BUNDLE CURL_CA_BUNDLE PIP_CERT CARGO_HTTP_CAINFO CARGO_HTTP_PROXY GIT_SSL_CAINFO NODE_EXTRA_CA_CERTS RUSTUP_HOME CARGO_HOME"\n' \
       > /etc/sudoers.d/agent && chmod 0440 /etc/sudoers.d/agent

# The filtering proxy's certificate authority, so that package tools accept the inspected connections.
COPY sandbox-proxy-ca.crt /usr/local/share/ca-certificates/sandbox-proxy-ca.crt
RUN update-ca-certificates \
    && printf 'Acquire::http::Proxy "http://proxy:3128";\nAcquire::https::Proxy "http://proxy:3128";\n' \
       > /etc/apt/apt.conf.d/90sandbox-proxy \
    && printf '[global]\ncert = /etc/ssl/certs/ca-certificates.crt\n' > /etc/pip.conf \
    && git config --system http.sslCAInfo /etc/ssl/certs/ca-certificates.crt

ENV LANG=C.UTF-8 \
    RUSTUP_HOME=/opt/rust/rustup CARGO_HOME=/opt/rust/cargo \
    PATH=/opt/rust/cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    http_proxy=http://proxy:3128 https_proxy=http://proxy:3128 HTTP_PROXY=http://proxy:3128 \
    HTTPS_PROXY=http://proxy:3128 no_proxy=localhost,127.0.0.1 NO_PROXY=localhost,127.0.0.1 \
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt SSL_CERT_DIR=/etc/ssl/certs \
    REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt CURL_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
    PIP_CERT=/etc/ssl/certs/ca-certificates.crt CARGO_HTTP_CAINFO=/etc/ssl/certs/ca-certificates.crt \
    CARGO_HTTP_PROXY=http://proxy:3128 GIT_SSL_CAINFO=/etc/ssl/certs/ca-certificates.crt \
    NODE_EXTRA_CA_CERTS=/usr/local/share/ca-certificates/sandbox-proxy-ca.crt

# Stable Rust through rustup, owned by the trial user so that it can add toolchains and components itself.
# The build reaches the internet directly; trials reach it only through the proxy.
RUN mkdir -p /opt/rust && chown agent:agent /opt/rust
USER agent
RUN env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u CARGO_HTTP_PROXY \
        sh -c 'curl --proto "=https" --tlsv1.2 -sSf https://sh.rustup.rs -o /tmp/rustup-init.sh \
        && sh /tmp/rustup-init.sh -y --no-modify-path --profile minimal --default-toolchain "$0" \
           --component rustfmt --component clippy && rm /tmp/rustup-init.sh' "$RUST_VERSION" \
    && rustc --version && cargo --version && rustup toolchain list
USER root

COPY submit /usr/local/bin/submit
RUN chmod 0755 /usr/local/bin/submit && mkdir -p /work /run/submit && chown agent:agent /work

USER agent
WORKDIR /work
CMD ["sleep", "infinity"]
