#!/usr/bin/env bash
set -euo pipefail
[[ $SOURCE_RUN =~ ^[1-9][0-9]*$ ]]
[[ -z ${IMAGE_SHA256:-} || $IMAGE_SHA256 =~ ^[0-9a-f]{64}$ ]]
test ! -e r141-input
r=$(gh api "repos/$GITHUB_REPOSITORY/actions/runs/$SOURCE_RUN")
jq -e --arg repo "$GITHUB_REPOSITORY" --arg sha "$GITHUB_SHA" '
  .head_repository.full_name==$repo and .head_sha==$sha and
  .event=="workflow_dispatch" and .conclusion=="success" and
  (.path==".github/workflows/build-firmware.yml" or .path==".github/workflows/build-plus.yml")' <<<"$r" >/dev/null
SOURCE_ATTEMPT=$(jq -r .run_attempt <<<"$r")
export SOURCE_ATTEMPT SOURCE_SHA="$GITHUB_SHA"
gh run download "$SOURCE_RUN" --repo "$GITHUB_REPOSITORY" --name "S1f-pool-$SOURCE_RUN-$SOURCE_ATTEMPT" --dir r141-input
python3 scripts/r141.py select r141-input
(cd r139-out && sha256sum -c SHA256SUMS)
