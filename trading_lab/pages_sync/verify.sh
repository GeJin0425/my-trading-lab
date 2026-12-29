#!/usr/bin/env bash
# Only ask Cloudflare to read its fixed public origin. No deploy credentials.
set -euo pipefail
release=${1:?expected GitHub Actions run ID and attempt}
site="https://gejingr50.pages.dev"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
fetch() { curl --fail --silent --show-error --connect-timeout 8 --max-time 40 "$@"; }
for delay in 0 10 15 25 35 45 60; do
  sleep "$delay"
  if ! fetch -X POST "$site/sync" -o "$scratch/status.json"; then
    echo "Waiting for the published site to reach Cloudflare."
    continue
  fi
  cat "$scratch/status.json"
  echo
  if ! jq -e --arg id "$release" '.release == $id' "$scratch/status.json" > /dev/null; then
    continue
  fi
  complete=true
  for board in gr50 cr18 ur30; do
    route="$board/"
    if [[ "$board" == gr50 ]]; then route=""; fi
    if fetch "$site/$route" -o "$scratch/$board.html" &&
        grep -Fq "<meta name=\"boards-release\" content=\"$release/$board\">" "$scratch/$board.html"; then
      echo "$board $release OK"
    else
      echo "$board is not yet on release $release"
      complete=false
    fi
  done
  if [[ "$complete" == true ]]; then
    echo "All three boards verified at $site/ ($release)." | tee -a "$GITHUB_STEP_SUMMARY"
    exit 0
  fi
done
echo "::error::Could not confirm all three Cloudflare boards for $release. Re-run the sync job after checking GitHub Pages."
exit 1
