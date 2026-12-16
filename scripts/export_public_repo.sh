#!/bin/sh
# Copies this repo without plans, notes and Claude files, also in its history, to a new folder.
#
#   sh scripts/export_public_repo.sh <new folder>
#
# The same commits always get the same new hashes, so a later export adds to what is already public.
# Nothing is pushed. The public remote must never be added to this repo: its history holds the private files.
set -e
target=$1
[ -n "$target" ] && [ ! -e "$target" ] || { echo "usage: $0 <new folder>" >&2; exit 1; }
branch=$(git rev-parse --abbrev-ref HEAD)
git clone --quiet --no-local --no-tags --single-branch --branch "$branch" . "$target"
cd "$target"
git remote remove origin
git branch -M main
export FILTER_BRANCH_SQUELCH_WARNING=1
git filter-branch --prune-empty --index-filter \
    'git rm -r -q --cached --ignore-unmatch -- CLAUDE.md .claude "KE_HOACH*.md" "LoTrinh*.md" docs' -- main > /dev/null
# Drop the unfiltered commits from the copy.
git update-ref -d refs/original/refs/heads/main
git reflog expire --expire=now --all
git gc --quiet --prune=now
echo "files that must not be here: $(git log --all --name-only --format= | grep -c -E '^(CLAUDE\.md|\.claude/|KE_HOACH|LoTrinh|docs/)' || true)"
