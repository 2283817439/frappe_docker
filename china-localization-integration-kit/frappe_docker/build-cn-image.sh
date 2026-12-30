#!/usr/bin/env bash
set -Eeuo pipefail

# Run from the root of a frappe_docker checkout.
# Keep apps.json in that root and pass it as a BuildKit secret, never as --build-arg.

: "${IMAGE:?Set IMAGE, e.g. registry.example.com/acme/erpnext-cn}"
: "${IMAGE_TAG:?Set IMAGE_TAG to an immutable release/commit tag}"

FRAPPE_PATH="${FRAPPE_PATH:-https://github.com/frappe/frappe}"
FRAPPE_BRANCH="${FRAPPE_BRANCH:-v16.69.1}"
PLATFORM="${PLATFORM:-linux/amd64}"

if [[ ! -f apps.json ]]; then
  echo "ERROR: apps.json is missing at the frappe_docker repository root." >&2
  echo "Copy apps.json.example, then replace the custom app repository placeholder." >&2
  exit 2
fi

if grep -q '<OWNER>\|<APP_REPO>' apps.json; then
  echo "ERROR: apps.json still contains a placeholder repository." >&2
  exit 2
fi

# Validate that apps.json is syntactically valid JSON before starting BuildKit.
python3 -m json.tool apps.json >/dev/null

docker buildx build \
  --platform "${PLATFORM}" \
  --build-arg "FRAPPE_PATH=${FRAPPE_PATH}" \
  --build-arg "FRAPPE_BRANCH=${FRAPPE_BRANCH}" \
  --secret "id=apps_json,src=apps.json" \
  --file images/layered/Containerfile \
  --tag "${IMAGE}:${IMAGE_TAG}" \
  --push \
  .
