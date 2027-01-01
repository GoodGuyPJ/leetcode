#!/usr/bin/env python3
"""Daily file, promotion to main, and progress table. Run from a checkout of main."""
import datetime as dt, json, os, re, shutil, subprocess, sys, tempfile, urllib.request
from pathlib import Path

DAILY, CONTEST = "feature-dailyProblem", "feature-contest"
MAIN = Path.cwd()
TODAY = dt.datetime.now(dt.timezone.utc).date().isoformat()  # LeetCode's day is UTC
DMY = dt.date.fromisoformat(TODAY).strftime("%Y-%m-%d")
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

SHORT = {"Dynamic Programming": "DP", "Heap (Priority Queue)": "Heap",
         "Binary Indexed Tree": "Fenwick Tree"}

def pick_topic(tags):
    names = [t["name"] for t in tags or []]
    best = next((p for p in PRIORITY if p in names), names[0] if names else "Unsorted")
    return SHORT.get(best, best)

def iso(text):
    """Accept both 27-12-2026 (old names) and 2026-12-27."""
    fmt = "%d-%m-%Y" if text[2] == "-" else "%Y-%m-%d"
    return dt.datetime.strptime(text, fmt).date().isoformat()

def rename_dates(tree, branch):
    """Year-first names, so every folder sorts by date."""
    old = list((tree / ALL).glob("??-??-???? - *.cpp"))
    for f in old:
        new = f.with_name(iso(f.name[:10]) + f.name[10:])
        if types_path(f).exists():
            types_path(f).rename(types_path(new))
        f.rename(new)
    if old:
        commit_push(tree, branch, [ALL], "refactor: year-first file names")

def fetch_tags(slug):
    try:
        if os.getenv("LEETCODE_MOCK"):
            data = json.loads(Path(os.environ["LEETCODE_MOCK"]).read_text())
        else:
            query = 'query($s: String!) { question(titleSlug: $s) { topicTags { name } } }'
            req = urllib.request.Request("https://leetcode.com/graphql",
                json.dumps({"query": query, "variables": {"s": slug}}).encode(),
                {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0",
                 "Referer": "https://leetcode.com"})
            data = json.load(urllib.request.urlopen(req, timeout=30))
        return data["data"]["question"]["topicTags"]
    except Exception as e:
        print(f"::warning::Could not fetch topics for {slug}: {e}")
        return None

def fill_topics(tree):
    """Add the Topic line to files that do not have one yet."""
    for f in sorted((tree / ALL).glob("*.cpp")):
        text = f.read_text(errors="ignore")
        url = re.search(r"^// https://leetcode\.com/problems/([\w-]+).*$", text, re.M)
        if not url or re.search(r"^// Topic:(?![ \t]*Unsorted)", text, re.M):
            continue
        tags = fetch_tags(url.group(1))
        if not tags:
            continue
        text = re.sub(r"^// Topic:.*\n", "", text, flags=re.M)
        url = re.search(r"^// https://leetcode\.com/.*$", text, re.M)
        f.write_text(text[:url.end()] + f"\n// Topic: {pick_topic(tags)}" + text[url.end():])
        commit_push(tree, DAILY, [str(f.relative_to(tree))], f"chore: topic for {f.stem}")

def sync_branch(tree, branch):
    """Merge main into a feature branch so you never have to merge by hand."""
    try:
        git("fetch", "origin", "main", branch)
        git("reset", "--hard", f"origin/{branch}", cwd=tree)
        try:
            git("merge", "--no-edit", "origin/main", cwd=tree)
        except subprocess.CalledProcessError:
            # Your solutions: the feature branch wins. Everything else: main wins.
            for p in git("-c", "core.quotepath=off", "diff", "--name-only",
                         "--diff-filter=U", cwd=tree).splitlines():
                mine = p.startswith((ALL + "/", "contests/", "extra/"))
                try:
                    git("checkout", "--ours" if mine else "--theirs", "--", p, cwd=tree)
                    git("add", "--", p, cwd=tree)
                except subprocess.CalledProcessError:  # deleted on one side
                    if mine and (tree / p).exists():
                        git("add", "--", p, cwd=tree)
                    else:
                        git("rm", "-q", "--force", "--", p, cwd=tree)
            git("commit", "--no-edit", cwd=tree)
        git("push", "origin", f"HEAD:{branch}", cwd=tree)
    except subprocess.CalledProcessError as e:
        print(f"::warning::Could not sync {branch}: {e.stderr}")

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
        day = iso(date)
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

NOT_DONE = "// Status: Not done for this day"

def mark_missed(tree):
    """Once a day is over, label an empty file and show it on main too."""
    day = lambda f: iso(f.name[:10])
    for f in sorted((tree / ALL).glob("*.cpp")):
        lines = f.read_text(errors="ignore").splitlines()
        if solved(f):
            if NOT_DONE in lines:  # pasted later: drop the label
                f.write_text("\n".join(l for l in lines if l != NOT_DONE) + "\n")
                commit_push(tree, DAILY, [str(f.relative_to(tree))], f"chore: solved late {f.stem}")
            continue
        if day(f) >= TODAY:
            continue
        rel = str(f.relative_to(tree))
        if NOT_DONE not in lines:
            f.write_text("\n".join([NOT_DONE, *lines]) + "\n")
            commit_push(tree, DAILY, [rel], f"chore: not done {f.stem}")
        dest = MAIN / rel
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, dest)
            commit_push(MAIN, "main", [rel], f"chore: not done {f.stem}")

def build_topics():
    """DailyLeetcode/<Topic>/<Day date - problem>.cpp, rebuilt from AllDaily."""
    root = MAIN / TOPICS
    shutil.rmtree(root, ignore_errors=True)
    for f in sorted((MAIN / ALL).glob("*.cpp")):
        if not solved(f):
            continue
        m = re.search(r"^// Topic:[ \t]*(.+)$", f.read_text(errors="ignore"), re.M)
        topic = m.group(1).strip() if m else "Unsorted"
        folder = root / safe(SHORT.get(topic, topic))
        folder.mkdir(parents=True, exist_ok=True)
        weekday = dt.date.fromisoformat(f.name[:10]).strftime("%A")
        shutil.copy(f, folder / f"{f.name[:10]} {weekday}{f.name[10:]}")
    if root.exists() or git("ls-files", TOPICS):
        commit_push(MAIN, "main", [TOPICS], "docs: update topic folders")

DEFAULT_TYPES = """struct ListNode { int val; ListNode* next;
 ListNode(int v=0, ListNode* n=nullptr): val(v), next(n) {} };
struct TreeNode { int val; TreeNode* left; TreeNode* right;
 TreeNode(int v=0, TreeNode* l=nullptr, TreeNode* r=nullptr): val(v), left(l), right(r) {} };
"""

# Functions LeetCode supplies itself, so they are not in your pasted code
PLATFORM_APIS = """bool isBadVersion(int version);
int guess(int num);
int rand7();
int read4(char* buf4);
"""

def split_approaches(code):
    """Put each extra 'class Solution' in its own namespace so several approaches can share a file."""
    starts = [m.start() for m in re.finditer(r"^[ \t]*class[ \t]+Solution\b", code, re.M)]
    for n, pos in reversed(list(enumerate(starts))[1:]):
        end = starts[n + 1] if n + 1 < len(starts) else len(code)
        code = code[:pos] + f"namespace approach{n + 1} {{\n" + code[pos:end] + "\n}\n" + code[end:]
    return code

def compiles(f):
    types = types_path(f)
    src = "#include <bits/stdc++.h>\nusing namespace std;\n" + DEFAULT_TYPES + PLATFORM_APIS
    if types.exists():
        src += f'#include "{types.resolve()}"\n'
    src += split_approaches(f.read_text(errors="ignore"))
    r = subprocess.run(["g++", "-std=c++2b", "-fsyntax-only", "-x", "c++", "-"],
                       input=src, text=True, capture_output=True)
    if r.returncode:
        # Warn only: LeetCode already judged this code, so never block your day on this check
        print(f"::warning::{f.name} did not compile here. Copied to main anyway.\n{r.stderr}")
    return r.returncode == 0

def promote(tree, branch, top):
    ok = True
    for f in sorted((tree / top).rglob("*.cpp")):
        rel = f.relative_to(tree)
        dest = MAIN / rel
        if not solved(f) or (dest.exists() and dest.read_bytes() == f.read_bytes()):
            continue
        compiles(f)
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
    for f in sorted(files, key=lambda p: p.name[:10], reverse=True):
        done = (MAIN / f.relative_to(tree)).exists() and solved(MAIN / f.relative_to(tree))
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
    for tree, branch in ((daily, DAILY), (MAIN, "main")):
        rename_dates(tree, branch)
    sync_branch(daily, DAILY)
    sync_branch(contest, CONTEST)
    ensure_daily(daily)
    fill_topics(daily)
    mark_missed(daily)
    ok = promote(daily, DAILY, ALL)
    ok = promote(daily, DAILY, "extra") and ok
    ok = promote(contest, CONTEST, "contests") and ok
    build_topics()
    progress(daily)
    sync_branch(daily, DAILY)
    sync_branch(contest, CONTEST)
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