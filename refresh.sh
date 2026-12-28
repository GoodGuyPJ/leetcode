#!/usr/bin/env bash
# Get the latest from GitHub, then either say "Done for today" or open today's problem.
{ # read the whole script first: switching branches may replace this file
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 1
DAILY=feature-dailyProblem
git fetch -q --prune origin || { echo "Could not reach GitHub. Check your internet."; exit 1; }

current=$(git branch --show-current)
for b in main $DAILY feature-contest; do
  git show-ref -q "refs/remotes/origin/$b" || continue
  if [[ $b == "$current" ]]; then
    if git pull -q --rebase --autostash origin "$b"; then echo "updated  $b"
    else echo "CONFLICT on $b. Run 'git status' and send a screenshot."; exit 1; fi
  elif git fetch -q . "origin/$b:$b" 2>/dev/null; then echo "updated  $b"
  else echo "note: $b has commits that are not on GitHub yet"; fi
done
[[ ${1:-} == --update-only ]] && exit 0

today=$(date -u +%Y-%m-%d)   # LeetCode's day changes at 5:30 AM IST
find_today() { git -c core.quotepath=off ls-tree -r --name-only "$1" -- AllDaily | grep -F "AllDaily/$today - " | head -1; }
has_code() { [[ -n $(sed 's://.*::' | tr -d '[:space:]') ]]; }

echo
file=$(find_today "origin/$DAILY")
if [[ -z $file ]]; then
  echo "Today's problem ($today) is not created yet."
  echo "On GitHub open Actions > leetcode > Run workflow > sync, then run this again."
  exit 0
fi
name=${file#AllDaily/????-??-?? - }; name=${name%.cpp}

done_file=$(find_today origin/main)
if [[ -n $done_file ]] && git show "origin/main:$done_file" | has_code; then
  echo "DONE for today: $name"; exit 0
fi
if git show "origin/$DAILY:$file" | has_code; then
  echo "Code is pushed for: $name"
  echo "It is not on main yet. Check the Actions tab: green = wait a minute, red = code did not compile."
  exit 0
fi

echo "NOT done yet: $name"
if [[ $(git branch --show-current) != "$DAILY" ]]; then
  git switch -q "$DAILY" || { echo "Commit or undo your changes above, then run this again."; exit 1; }
fi
git pull -q --rebase --autostash origin "$DAILY" || { echo "CONFLICT. Run 'git status' and send a screenshot."; exit 1; }
if has_code < "$file"; then
  echo "Your code is in the file but not pushed. Run commit.sh."
else
  echo "Paste your code here, save, then run commit.sh:"
fi
echo "  $file"
command -v code >/dev/null && code "$file"
exit 0
}
