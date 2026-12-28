# LeetCode

| Folder on `main` | What is in it |
|---|---|
| `AllDaily/` | Every daily problem in one list |
| `DailyLeetcode/<Topic>/` | The same problems by topic, with day and date |
| `contests/<name>/` | One folder per contest |
| `extra/` | Any other question |

Daily record: [PROGRESS.md](PROGRESS.md)

## Get the latest
`bash refresh.sh` updates all branches. It says **DONE for today**, or switches to `feature-dailyProblem` and opens today's file.

## Daily
Paste below the comments in today's file in `AllDaily/` on `feature-dailyProblem`, or run `commit.sh`.
`DailyLeetcode/` is filled automatically.

## Contest
Actions > leetcode > Run workflow > `contest`, type the name.
Paste into `contests/<name>/Q1.cpp` on `feature-contest` after the contest ends.

## Extra
Add any `.cpp` file under `extra/` on `feature-dailyProblem`.
