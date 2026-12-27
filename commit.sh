#!/usr/bin/env bash
# Switch branch, paste, commit and push. Run from the repo: bash commit.sh
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

# keep this helper on every branch without committing it
grep -qx "commit.sh" .git/info/exclude 2>/dev/null || echo "commit.sh" >> .git/info/exclude

ask() { local a; read -r -p "$1 (y/n): " a || exit 0; [[ $a == [Yy]* ]]; }
pull() {
  git rev-parse --abbrev-ref '@{u}' >/dev/null 2>&1 || return 0
  git pull --rebase --autostash || { echo "Pull failed. Fix the conflict shown above, then run again."; exit 1; }
}

echo "You are on: $(git branch --show-current)"

# 1. switch branch
if ask "Switch branch?"; then
  git fetch --prune origin
  mapfile -t branches < <(git for-each-ref --format='%(refname:lstrip=3)' refs/remotes/origin | grep -vx HEAD)
  PS3="Branch number: "
  select b in "${branches[@]}"; do [[ -n ${b:-} ]] && break; echo "Pick a number from the list."; done
  [[ -n ${b:-} ]] || exit 0
  git switch "$b"
fi
pull
branch=$(git branch --show-current)

# open today's file on the daily branch (LeetCode's day is UTC)
if [[ $branch == feature-dailyProblem ]]; then
  today=$(ls AllDaily/"$(date -u +%d-%m-%Y) - "*.cpp 2>/dev/null | head -1 || true)
  if [[ -n $today ]]; then
    echo "Today's file: $today"
    command -v code >/dev/null && code "$today" || true
    read -r -p "Paste your code, SAVE the file, then press Enter... " _ || exit 0
  else
    echo "Today's file is not here yet. Run the leetcode workflow on GitHub, then run this again."
  fi
fi

# 2. commit
if [[ -z $(git status --porcelain) ]]; then echo "Nothing to commit. Bye."; exit 0; fi
git status --short
ask "Commit and push these to '$branch'?" || { echo "Nothing committed. Bye."; exit 0; }
if [[ $branch == main ]]; then
  ask "main is filled by automation. Really commit to main?" || exit 0
fi
git add -A

names=()
while IFS= read -r f; do
  case $f in
    AllDaily/*.cpp)
      name=$(basename "$f" .cpp)
      names+=("${name#??-??-???? - }") ;;
    extra/*.cpp)
      names+=("$(basename "$f" .cpp)") ;;
    contests/*.cpp)
      names+=("$(basename "$(dirname "$f")") $(basename "$f" .cpp)") ;;
  esac
done < <(git diff --cached --name-only --diff-filter=AM)

if ((${#names[@]})); then
  msg="solve: $(printf '%s, ' "${names[@]}")"; msg=${msg%, }
else
  msg="chore: update $(git diff --cached --name-only | head -3 | paste -sd ' ' -)"
fi

echo "Suggested message: $msg"
if ! ask "Use this message?"; then
  read -r -p "Your message: " own || exit 0
  [[ -n $own ]] && msg=$own || echo "Empty, so using the suggested one."
fi

git commit -m "$msg"
pull
git push -u origin "$branch"
echo "Pushed. Check the Actions tab for the green tick."
