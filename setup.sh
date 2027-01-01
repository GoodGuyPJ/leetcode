#!/usr/bin/env bash
# Usage: bash setup.sh https://github.com/<you>/<empty-repo>.git
set -euo pipefail
[ $# -eq 1 ] || { echo "Usage: bash setup.sh <empty repo URL>"; exit 1; }
cd "$(dirname "$0")"
git init -q
git symbolic-ref HEAD refs/heads/main
git add .github tools contests README.md .gitignore .gitattributes setup.sh commit.sh refresh.sh
git commit -qm "chore: set up repository"
git remote add origin "$1"
git push -u origin main
for b in feature-dailyProblem feature-contest; do
  git branch "$b"
  git push -u origin "$b"
done
echo "Done. Now open Actions, choose leetcode, and press Run workflow."
