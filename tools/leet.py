#!/usr/bin/env python3
"""Daily folder, promotion to main, and progress table. Run from a checkout of main."""
import datetime as dt, json, os, re, shutil, subprocess, sys, tempfile, urllib.request
from pathlib import Path

DAILY, CONTEST = "feature-dailyProblem", "feature-contest"
MAIN = Path.cwd()
TODAY = dt.datetime.now(dt.timezone.utc).date().isoformat()  # LeetCode's day is UTC
BOT = ["-c", "user.name=github-actions[bot]",
       "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com"]
QUERY = """{ activeDailyCodingChallengeQuestion { date link question {
 questionFrontendId title titleSlug difficulty codeSnippets { langSlug code } } } }"""

def git(*args, cwd=MAIN):
    return subprocess.run(["git", *BOT, *args], cwd=cwd, check=True,
                          capture_output=True, text=True).stdout.strip()

def checkout(branch):
    path = Path(tempfile.mkdtemp()) / branch
    git("fetch", "origin", branch)
    git("worktree", "add", "--detach", str(path), f"origin/{branch}")
    return path

def commit_push(tree, branch, paths, msg, author=None):
    git("add", "--", *paths, cwd=tree)
    if not git("status", "--porcelain", "--", *paths, cwd=tree):
        return
    git("commit", "-m", msg, *([f"--author={author}"] if author else []), cwd=tree)
    for attempt in range(3):
        try:
            git("push", "origin", f"HEAD:{branch}", cwd=tree)
            return
        except subprocess.CalledProcessError:
            if attempt == 2: raise
            git("pull", "--rebase", "origin", branch, cwd=tree)

def solved(f):
    """True when the file holds something other than comments and blank lines."""
    code = re.sub(r"//[^\n]*|/\*.*?\*/", "", f.read_text(errors="ignore"), flags=re.S)
    return bool(code.strip())

def fetch_daily():
    try:
        if os.getenv("LEETCODE_MOCK"):
            data = json.loads(Path(os.environ["LEETCODE_MOCK"]).read_text())
        else:
            req = urllib.request.Request("https://leetcode.com/graphql",
                json.dumps({"query": QUERY}).encode(),
                {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0",
                 "Referer": "https://leetcode.com"})
            data = json.load(urllib.request.urlopen(req, timeout=30))
        d = data["data"]["activeDailyCodingChallengeQuestion"]
        return d if d["date"] == TODAY else None
    except Exception as e:
        print(f"::warning::Could not fetch the daily problem: {e}")
        return None

def types_from(snippet):
    """LeetCode ships ListNode/TreeNode/Node as a comment. Turn it into real code."""
    for block in re.findall(r"/\*(.*?)\*/", snippet, re.S):
        if "Definition for" in block:
            lines = [re.sub(r"^\s*\* ?", "", l) for l in block.splitlines()]
            start = next((i for i, l in enumerate(lines)
                          if re.match(r"\s*(struct|class)\b", l)), None)
            if start is not None:
                return "\n".join(lines[start:]).rstrip() + "\n"
    return None

def day_dirs(tree):
    y, m, _ = TODAY.split("-")
    return sorted((tree / "daily" / y / m).glob(f"{TODAY}*"))

def ensure_daily(tree):
    have = day_dirs(tree)
    info = fetch_daily()
    if have:
        return
    header, readme, types, slug = f"// {TODAY}", f"# {TODAY}\n", None, TODAY
    if info:
        q = info["question"]
        url = "https://leetcode.com" + info["link"]
        slug = f"{TODAY}-{q['titleSlug']}"
        title = f"{q['questionFrontendId']}. {q['title']} ({q['difficulty']})"
        header = f"// {title}\n// {url}"
        readme = f"# {title}\n\n{url}\n\nApproach:\n\nTime:\nSpace:\n"
        cpp = next((s["code"] for s in q["codeSnippets"] or [] if s["langSlug"] == "cpp"), "")
        types = types_from(cpp)
    y, m, _ = TODAY.split("-")
    folder = tree / "daily" / y / m / slug
    folder.mkdir(parents=True)
    (folder / "solution.cpp").write_text(header + "\n// Paste your accepted code below.\n\n")
    (folder / "README.md").write_text(readme)
    if types:
        (folder / "types.h").write_text(types)
    commit_push(tree, DAILY, ["daily"], f"chore: add {slug}")

DEFAULT_TYPES = """struct ListNode { int val; ListNode* next;
 ListNode(int v=0, ListNode* n=nullptr): val(v), next(n) {} };
struct TreeNode { int val; TreeNode* left; TreeNode* right;
 TreeNode(int v=0, TreeNode* l=nullptr, TreeNode* r=nullptr): val(v), left(l), right(r) {} };
"""

def compiles(f):
    types = f.parent / "types.h"
    src = "#include <bits/stdc++.h>\nusing namespace std;\n"
    src += f'#include "{types.resolve()}"\n' if types.exists() else DEFAULT_TYPES
    src += f'#include "{f.resolve()}"\n'
    r = subprocess.run(["g++", "-std=c++2b", "-fsyntax-only", "-x", "c++", "-"],
                       input=src, text=True, capture_output=True)
    if r.returncode:
        print(f"::error::{f.name} does not compile\n{r.stderr}")
    return r.returncode == 0

def promote(tree, branch, top):
    ok = True
    for f in sorted((tree / top).rglob("*.cpp")):
        rel = f.relative_to(tree)
        dest = MAIN / rel
        if not solved(f):
            continue
        extras = [p for p in (f.parent / "README.md", f.parent / "types.h") if p.exists()]
        if all((MAIN / p.relative_to(tree)).exists() and
               (MAIN / p.relative_to(tree)).read_bytes() == p.read_bytes()
               for p in [f, *extras]):
            continue
        if not compiles(f):
            ok = False
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        paths = []
        for p in [f, *extras]:
            shutil.copy(p, MAIN / p.relative_to(tree))
            paths.append(str(p.relative_to(tree)))
        # Keep you as the author so the commit counts on your contribution graph
        author = git("log", "-1", "--format=%an <%ae>", "--", str(rel), cwd=tree)
        commit_push(MAIN, "main", paths, f"solve: {rel.parent.name}/{f.stem}", author)
    return ok

def progress(tree):
    rows = []
    for d in sorted((tree / "daily").glob("*/*/*"), reverse=True):
        done = (MAIN / d.relative_to(tree) / "solution.cpp").exists()
        rows.append(f"| {d.name[:10]} | {d.name[11:] or '-'} | {'Yes' if done else 'No'} |")
    (MAIN / "PROGRESS.md").write_text(
        "# Daily progress\n\n| Date | Problem | Done |\n|---|---|---|\n" + "\n".join(rows) + "\n")
    commit_push(MAIN, "main", ["PROGRESS.md"], "docs: update progress")

def output(**kv):
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.writelines(f"{k}={v}\n" for k, v in kv.items())

def sync():
    git("pull", "--rebase", "origin", "main")
    daily, contest = checkout(DAILY), checkout(CONTEST)
    ensure_daily(daily)
    ok = promote(daily, DAILY, "daily")
    ok = promote(contest, CONTEST, "contests") and ok
    progress(daily)
    today = [MAIN / d.relative_to(daily) / "solution.cpp" for d in day_dirs(daily)]
    output(date=TODAY, solved=str(any(p.exists() for p in today)).lower())
    return ok

def new_contest(name):
    name = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not name:
        sys.exit("Give a contest name, e.g. weekly-contest-500")
    tree = checkout(CONTEST)
    folder = tree / "contests" / name
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(1, 5):
        f = folder / f"Q{i}.cpp"
        if not f.exists():
            f.write_text(f"// {name} Q{i}\n// Paste your accepted code below.\n\n")
    commit_push(tree, CONTEST, ["contests"], f"chore: add {name}")

if __name__ == "__main__":
    if sys.argv[1] == "contest":
        new_contest(sys.argv[2])
    elif not sync():
        sys.exit(1)
