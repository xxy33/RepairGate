#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
image_tag="${1:-skillflow/harbor-cli-base:ubuntu24.04}"

# ==============================================================
# Optional outbound proxy.
# Default: no proxy. If you need an outbound HTTP proxy during the build
# (e.g. behind a corporate firewall, or routing through a host-side proxy
# like Clash / mitmproxy), export PROXY_URL before invoking, e.g.:
#   PROXY_URL=http://host.docker.internal:7890 bash build.sh
# ==============================================================
PROXY_URL="${PROXY_URL:-}"

PROXY_ARGS=()
if [[ -n "${PROXY_URL}" ]]; then
    PROXY_ARGS=(
        --build-arg HTTP_PROXY="${PROXY_URL}"
        --build-arg HTTPS_PROXY="${PROXY_URL}"
        --build-arg NO_PROXY="localhost,127.0.0.1"
        --add-host=host.docker.internal:host-gateway
    )
fi

docker build \
    --build-arg BASE_IMAGE="${BASE_IMAGE:-ubuntu:24.04}" \
    --build-arg NODE_VERSION="${NODE_VERSION:-22}" \
    --build-arg NVM_VERSION="${NVM_VERSION:-v0.40.2}" \
    --build-arg CLAUDE_CODE_VERSION="${CLAUDE_CODE_VERSION:-latest}" \
    --build-arg QWEN_CODE_VERSION="${QWEN_CODE_VERSION:-latest}" \
    --build-arg GEMINI_CLI_VERSION="${GEMINI_CLI_VERSION:-latest}" \
    --build-arg CODEX_CLI_VERSION="${CODEX_CLI_VERSION:-latest}" \
    --build-arg KIMI_CLI_VERSION="${KIMI_CLI_VERSION:-latest}" \
    "${PROXY_ARGS[@]}" \
    -t "$image_tag" \
    "$script_dir"

printf 'Built %s\n' "$image_tag"
printf 'Downstream Dockerfiles can use: FROM %s\n' "$image_tag"
