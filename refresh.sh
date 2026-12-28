#!/usr/bin/env bash
# Update every branch to the latest without leaving the one you are on.
{
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 1
git fetch --prune origin || { echo "Could not reach GitHub."; exit 1; }
current=$(git branch --show-current)
for b in main feature-dailyProblem feature-contest; do
  git show-ref -q "refs/remotes/origin/$b" || continue
  if [[ $b == "$current" ]]; then
    if git pull -q --rebase --autostash origin "$b"; then echo "updated  $b (you are here)"
    else echo "CONFLICT on $b: fix the files shown by 'git status'"; exit 1; fi
  elif git fetch -q . "origin/$b:$b" 2>/dev/null; then echo "updated  $b"
  else echo "skipped  $b (it has local commits that are not on GitHub)"; fi
done
exit 0
}
