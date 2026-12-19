#!/usr/bin/env bash
# Conflict-proof commit+push for workflow state/bundle commits.
# Usage: commit_and_push.sh "commit message" path [path...]
# On rebase conflict: state/*.json union-merged (scripts/merge_state.py),
# other files keep this run's generated version. Never leaves unmerged files.
set -u
MSG="$1"; shift
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
for p in "$@"; do [ -e "$p" ] && git add "$p"; done
if git diff --cached --quiet; then echo "no changes to commit"; exit 0; fi
git commit -m "$MSG" || exit 1
resolve_conflicts() {
  local f
  for f in $(git diff --name-only --diff-filter=U); do
    case "$f" in
      state/*.json)
        git show ":2:$f" > /tmp/ours.json 2>/dev/null || echo '{}' > /tmp/ours.json
        git show ":3:$f" > /tmp/theirs.json 2>/dev/null || echo '{}' > /tmp/theirs.json
        python3 scripts/merge_state.py /tmp/ours.json /tmp/theirs.json "$f" ;;
      *) git checkout --theirs -- "$f" 2>/dev/null || git checkout --ours -- "$f" ;;
    esac
    git add "$f"
  done
}
for i in 1 2 3 4 5; do
  git fetch origin main || { sleep 5; continue; }
  if git merge-base --is-ancestor origin/main HEAD; then
    git push origin HEAD:main && exit 0
  else
    if ! git rebase origin/main; then
      # resolve every conflict, continue until rebase completes
      for j in 1 2 3 4 5; do
        resolve_conflicts
        GIT_EDITOR=true git rebase --continue && break
        [ -z "$(git diff --name-only --diff-filter=U)" ] && break
      done
    fi
    if [ -n "$(git diff --name-only --diff-filter=U)" ]; then
      echo "::warning::unmerged files remain, aborting rebase cleanly"
      git rebase --abort || true
    else
      git push origin HEAD:main && exit 0
    fi
  fi
  sleep 5
done
echo "::error::commit_and_push failed after retries (no unmerged state left)"
git rebase --abort 2>/dev/null || true
exit 1
