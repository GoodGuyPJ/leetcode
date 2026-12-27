#!/usr/bin/env python3
"""Daily file, promotion to main, and progress table. Run from a checkout of main."""
import datetime as dt, json, os, re, shutil, subprocess, sys, tempfile, urllib.request
from pathlib import Path

DAILY, CONTEST = "feature-dailyProblem", "feature-contest"
MAIN = Path.cwd()
TODAY = dt.datetime.now(dt.timezone.utc).date().isoformat()  # LeetCode's day is UTC
DMY = dt.date.fromisoformat(TODAY).strftime("%d-%m-%Y")
ALL, TOPICS = "AllDaily", "DailyLeetcode"
BOT = ["-c", "user.name=github-actions[bot]",
       "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com"]
QUERY = """{ activeDailyCodingChallengeQuestion { date link question {
 questionFrontendId title titleSlug difficulty topicTags { name } codeSnippets { langSlug code } } } }"""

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

def safe(name):
    return re.sub(r'[<>:"/\\|?*]', "", name).strip(". ")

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

def types_path(f):
    """Hidden helper, only for problems that define their own Node type."""
    return f.parent / ".types" / (f.stem + ".h")

# Most specific first: LeetCode often lists "Array" before the real technique
PRIORITY = ["Segment Tree", "Binary Indexed Tree", "Trie", "Union Find", "Dynamic Programming",
    "Topological Sort", "Shortest Path", "Graph", "Backtracking", "Sliding Window",
    "Binary Search", "Monotonic Stack", "Monotonic Queue", "Heap (Priority Queue)",
    "Linked List", "Binary Search Tree", "Binary Tree", "Tree", "Stack", "Queue",
    "Greedy", "Two Pointers", "Prefix Sum", "Bit Manipulation", "Recursion",
    "Hash Table", "Math", "String", "Array"]

def pick_topic(tags):
    names = [t["name"] for t in tags or []]
    return next((p for p in PRIORITY if p in names), names[0] if names else "Unsorted")

def today_files(tree):
    return sorted((tree / ALL).glob(f"{DMY} - *.cpp"))

def migrate(tree, branch):
    """Move files from the earlier daily/ layouts into AllDaily/."""
    old = tree / "daily"
    if not old.exists():
        return
    for f in sorted(old.rglob("*.cpp")):
        if f.name == "solution.cpp":
            readme = f.parent / "README.md"
            first = readme.read_text().split("\n")[0] if readme.exists() else ""
            title = re.sub(r" \((Easy|Medium|Hard)\)$", "", first.lstrip("# "))
            name, date = title, f.parent.name[:10]
        else:
            name, date = f.stem[:-13], f.stem[-10:]
        day = dt.date.fromisoformat(date).strftime("%d-%m-%Y")
        (tree / ALL).mkdir(exist_ok=True)
        shutil.copy(f, tree / ALL / f"{day} - {safe(name) or 'Daily'}.cpp")
    shutil.rmtree(old)
    paths = ["daily"] + ([ALL] if (tree / ALL).exists() else [])
    if git("ls-files", "daily", cwd=tree):
        commit_push(tree, branch, paths, "refactor: move to AllDaily")

def ensure_daily(tree):
    extra = tree / "extra" / "README.md"
    if not extra.exists():
        extra.parent.mkdir(exist_ok=True)
        extra.write_text("Any other question: add a .cpp file here, in any subfolder.\n")
        commit_push(tree, DAILY, ["extra"], "docs: add extra folder")
    if today_files(tree):
        return
    info = fetch_daily()
    name, header, types, topic = "Daily", f"// {DMY}", None, "Unsorted"
    if info:
        q = info["question"]
        name = f"{q['questionFrontendId']}. {safe(q['title'])}"
        header = (f"// {q['questionFrontendId']}. {q['title']} ({q['difficulty']})\n"
                  f"// https://leetcode.com{info['link']}")
        cpp = next((c["code"] for c in q["codeSnippets"] or [] if c["langSlug"] == "cpp"), "")
        types = types_from(cpp)
        topic = pick_topic(q.get("topicTags"))
    f = tree / ALL / f"{DMY} - {name}.cpp"
    f.parent.mkdir(exist_ok=True)
    f.write_text(header + f"\n// Topic: {topic}\n// Approach:\n// Time:   Space:\n"
                 "// Paste your accepted code below.\n\n")
    if types and not re.search(r"(struct|class) (ListNode|TreeNode)\b", types):
        types_path(f).parent.mkdir(exist_ok=True)
        types_path(f).write_text(types)
    commit_push(tree, DAILY, [ALL], f"chore: add {f.stem}")

def build_topics():
    """DailyLeetcode/<Topic>/<Day date - problem>.cpp, rebuilt from AllDaily."""
    root = MAIN / TOPICS
    shutil.rmtree(root, ignore_errors=True)
    for f in sorted((MAIN / ALL).glob("*.cpp")):
        m = re.search(r"^// Topic:[ \t]*(.+)$", f.read_text(errors="ignore"), re.M)
        folder = root / (safe(m.group(1)) if m else "Unsorted")
        folder.mkdir(parents=True, exist_ok=True)
        weekday = dt.datetime.strptime(f.name[:10], "%d-%m-%Y").strftime("%A")
        shutil.copy(f, folder / f"{weekday} {f.name}")
    if root.exists() or git("ls-files", TOPICS):
        commit_push(MAIN, "main", [TOPICS], "docs: update topic folders")

DEFAULT_TYPES = """struct ListNode { int val; ListNode* next;
 ListNode(int v=0, ListNode* n=nullptr): val(v), next(n) {} };
struct TreeNode { int val; TreeNode* left; TreeNode* right;
 TreeNode(int v=0, TreeNode* l=nullptr, TreeNode* r=nullptr): val(v), left(l), right(r) {} };
"""

def compiles(f):
    types = types_path(f)
    src = "#include <bits/stdc++.h>\nusing namespace std;\n" + DEFAULT_TYPES
    if types.exists():
        src += f'#include "{types.resolve()}"\n'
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
        if not solved(f) or (dest.exists() and dest.read_bytes() == f.read_bytes()):
            continue
        if not compiles(f):
            ok = False
            continue
        files = [f] + ([types_path(f)] if types_path(f).exists() else [])
        paths = []
        for p in files:
            target = MAIN / p.relative_to(tree)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(p, target)
            paths.append(str(p.relative_to(tree)))
        # Keep you as the author so the commit counts on your contribution graph
        author = git("log", "-1", "--format=%an <%ae>", "--", str(rel), cwd=tree)
        commit_push(MAIN, "main", paths, f"solve: {f.stem}", author)
    return ok

def progress(tree):
    rows = []
    files = (tree / ALL).glob("*.cpp")
    for f in sorted(files, key=lambda p: (p.name[6:10], p.name[3:5], p.name[:2]), reverse=True):
        done = (MAIN / f.relative_to(tree)).exists()
        rows.append(f"| {f.name[:10]} | {f.stem[13:]} | {'Yes' if done else 'No'} |")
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
    migrate(daily, DAILY)
    migrate(MAIN, "main")
    ensure_daily(daily)
    ok = promote(daily, DAILY, ALL)
    ok = promote(daily, DAILY, "extra") and ok
    ok = promote(contest, CONTEST, "contests") and ok
    build_topics()
    progress(daily)
    today = [MAIN / f.relative_to(daily) for f in today_files(daily)]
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
