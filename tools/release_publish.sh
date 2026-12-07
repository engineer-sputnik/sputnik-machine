#!/usr/bin/env bash
# Publish an existing Git tag as a GitHub release with assets.
# Usage: release_publish.sh <tag> <title> <notes.md> <expected_commit> <sums_dir> <asset>...
# Requires `gh auth` with API access to the organisation (token is never printed).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
tag="$1"; title="$2"; notes="$3"; expect="$4"; sums_dir="$5"; shift 5
remote_commit=$(git ls-remote --tags origin "refs/tags/${tag}^{}" | awk '{print $1}')
if [ "$remote_commit" != "$expect" ]; then echo "ABORT: tag $tag -> $remote_commit, expected $expect"; exit 2; fi
for a in "$@"; do [ -s "$a" ] || { echo "ABORT: missing asset $a"; exit 3; }; done
(cd "$sums_dir" && sha256sum -c SHA256SUMS)
gh release create "$tag" --title "$title" --notes-file "$notes" --verify-tag --latest "$@"
echo "PUBLISHED"; gh release view "$tag" --json url,isPrerelease,tagName,targetCommitish,assets
