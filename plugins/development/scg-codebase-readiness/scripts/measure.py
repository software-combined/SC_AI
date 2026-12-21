"""Measure a repository for the codebase AI readiness audit.

Usage:  python3 -I measure.py <repo> [--path <folder>] > measure.json

Reads tracked files only and prints JSON. It never changes a file and never
runs the repository's code: it uses only git commands that do not read file
contents through filters, disables fsmonitor, optional locks, network access
and on-demand fetches, and runs git only from an absolute PATH folder. Python
3.9 or later, standard library only. Values it cannot measure are null, never
zero. The numbers are evidence; the agent still judges.
"""
import collections
import json
import os
import posixpath
import re
import subprocess
import sys
import time
from urllib.parse import unquote

# python3 -I leaves the script's own folder off the import path; add only that folder.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from measure_build import FORM, GENERATED, MANAGED, NATIVE, PROJECTS, build_scope  # noqa: E402
from measure_ci import ci_stats, signals  # noqa: E402
from report_targets import load_framework  # noqa: E402

SOURCE_EXT = NATIVE | MANAGED | {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".py", ".java", ".go", ".rb", ".php",
              ".swift", ".kt", ".rs", ".dart", ".vue", ".svelte", ".sql", ".css", ".scss"}
SKIP_DIRS = {"node_modules", "dist", "vendor", "third_party", "thirdparty", "third-party", "fixtures", "__snapshots__", "coverage", "obj", "target", ".next"}
SKIP_FILE = re.compile(r"(\.generated\.|\.gen\.|\.min\.|\.d\.ts$|\.designer\.cs$|-lock\.|\.lock$)", re.I)
DART_GENERATED_HEADER = re.compile(r"^// GENERATED CODE - DO NOT MODIFY BY HAND\r?\n", re.M)
TEST_FILE = re.compile(r"(\.test\.|\.spec\.|_test\.|_spec\.|_integration\.|\.integration\.|(^|/)test_[^/]*$|conftest\.py$"
                       r"|(?:(^|/)tests?|(?-i:Tests?))\.(cs|fs|vb|java|kt)$"
                       r"|(^|/)integration_test/.*\.dart$|(^|/)androidtest/.*\.(java|kt)$"
                       r"|(^|/)(tests?|__tests__|e2e|spec)/|\.tests?/)", re.I)
SWIFT_TEST_PATH = re.compile(r"(^|/)[^/]*Tests/|Tests?\.swift$|(^|/)tests?\.swift$")
CONFIG_FILE = re.compile(r"(^|/)[^/]*\.config\.[cm]?[jt]s$|(^|/)(setup|conftest)\.py$", re.I)
CATCH_ALL = {"utils", "util", "helpers", "common", "misc", "lib", "shared"}
# Files that belong at a repository root: entry documents, licences, dotfiles, manifests and configuration.
ROOT_FILE = re.compile(r"^(\..+|(README|LICEN[CS]E[\w.-]*|COPYING|NOTICE|CHANGELOG|CONTRIBUTING|SECURITY|CODE_OF_CONDUCT|THIRD_PARTY_NOTICES"
                       r"|AGENTS|CLAUDE|GEMINI|CODEOWNERS)(\.\w+)?|Makefile|justfile|Procfile|Gemfile|Rakefile|Jenkinsfile|Dockerfile[\w.-]*"
                       r"|CMakeLists\.txt|requirements[\w.-]*\.txt|pom\.xml|(build|settings)\.gradle(\.kts)?|gradlew(\.bat)?|mvnw(\.cmd)?"
                       r"|Podfile|Package\.swift|[\w.-]+\.(csproj|fsproj|vbproj|vcxproj|wixproj|tf|hcl|nix)|NuGet\.config|Directory\.Build\.\w+|Pipfile|Brewfile|Vagrantfile"
                       r"|config\.ru|phpunit\.xml(\.dist)?|WORKSPACE(\.bazel)?|BUILD(\.bazel)?|go\.work|mix\.exs|build\.sbt"
                       r"|[\w.-]+\.(json|jsonc|toml|ya?ml|lock|cfg|ini|mod|sum|slnx?|props|targets|properties)|[\w.-]*config\.[cm]?[jt]s)$", re.I)
PLAN_FOLDER = re.compile(r"^(plan|planning|roadmaps?|tasks?|todos?|proposals?|rfcs?)$", re.I)
SCREEN_EXT = {".tsx", ".jsx", ".vue", ".svelte", ".astro", ".css", ".scss", ".sass", ".less", ".html", ".cshtml", ".razor", ".xaml", ".axaml", ".ui", ".qml"}
THEME_PATH = re.compile(r"(theme|design-?tokens|palette|colou?rs|design-system|tailwind\.config)", re.I)
# Theme variable declarations (--name:, $name:, @name:) define colours rather than hard-code them.
VAR_DECL = re.compile(r"(--|[$@])[\w-]+\s*:[^;\n}]*")
# ponytail: a hex-looking anchor such as href="#add" also counts; the agent samples the top files before scoring.
COLOUR = re.compile(r"(?<![\w&])#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4})\b|\b(?:rgba?|hsla?)\(", re.I)
# Design rules by file name only: a rules file named for its folder (docs/design/rules.md) is not found; the agent looks.
DESIGN_DOC = re.compile(r"(^|/)(\d+[-_])?(ui[-_]ux|(ui|ux)[-_]design|design|ui|ux|brand([-_]and[-_]ui)?)([-_](rules|system|guide|guidelines|principles|standards|language))?\.md$", re.I)
STATUS_LINE = re.compile(r"^[ \t>*_-]*Status[*_]*[ \t]*:", re.I | re.M)
CODE_FENCE = re.compile(r"^[ \t]*(```|~~~).*?^[ \t]*\1", re.S | re.M)
INLINE_CODE = re.compile(r"`[^`\n]*`")
INLINE_LINK = re.compile(r"\]\(\s*(<[^<>\n]*>|[^)\s]+)")
REF_LINK = re.compile(r"^[ \t]*\[(?!\^)[^\]\n]+\]:[ \t]*(<[^>\n]*>|\S+)", re.M)
# No transport at all: a repository setting must never make git fetch or run a remote command.
# GIT_ALLOW_PROTOCOL overrides every protocol.<name>.allow in the repository config.
ENV = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="none")
SAFE = ["-c", "core.fsmonitor=false", "-c", "protocol.allow=never"]


def find_git():
    """Git from an absolute PATH folder only, never a program in the current or audited folder."""
    names = ("git.exe", "git") if os.name == "nt" else ("git",)
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        for name in names if os.path.isabs(folder) else ():
            path = os.path.join(folder, name)
            if os.path.isfile(path) and os.access(path, os.X_OK):
                return path
    return None


GIT = find_git()


def git(root, *args):
    done = subprocess.run([GIT, *SAFE, "-C", root, *args],
                          capture_output=True, env=ENV)
    return done.stdout.decode("utf-8", "replace").strip() if done.returncode == 0 else None


def tracked(root):
    """Regular tracked files, plus tracked symlinks listed apart (never followed). Submodules are skipped."""
    out = subprocess.run([GIT, *SAFE, "-C", root, "ls-files", "-s", "-z"],
                         capture_output=True, env=ENV, check=True).stdout.decode("utf-8", "replace")
    entries = [(e.split(" ", 1)[0], e.split("\t", 1)[1]) for e in out.split("\0") if e]
    # A hand-built index can list names that leave the folder: keep only plain relative paths.
    # Backslashes and colons are dropped too, because Windows reads them as folder or drive parts.
    entries = [(mode, p) for mode, p in entries if not p.startswith("/") and "\\" not in p
               and ":" not in p and not {"", ".", ".."} & set(p.split("/"))]
    return [p for mode, p in entries if mode in ("100644", "100755")], [p for mode, p in entries if mode == "120000"]


def read(path, limit=-1):
    # Never read through a link at any level, even one made after checkout. Root is a real path.
    # Returns None when the file cannot be read, so callers report it instead of counting zero.
    if os.path.realpath(path) != os.path.normpath(path):
        return None
    try:
        with open(path, encoding="utf-8", errors="replace", newline="") as handle:
            return handle.read(limit)
    except OSError:
        return None


def is_generated_dart(root, file):
    if not file.lower().endswith((".freezed.dart", ".g.dart")):
        return False
    header = read(os.path.join(root, file), limit=1024)
    return bool(header and DART_GENERATED_HEADER.search(header))


def is_test_file(file):
    if TEST_FILE.search(file):
        return True
    lower = file.lower()
    if posixpath.splitext(lower)[1] in NATIVE:
        return bool(re.search(r"(?:Tests?|[-_]tests?|(?:^|/)test-[^/]*)\.[^.]+$", file))
    return (lower.endswith(".swift") and "sources" not in lower.split("/")[:-1]
            and bool(SWIFT_TEST_PATH.search(file)))


def source_lines(text):
    return len(text.rstrip().split("\n")) if text.strip() else 0


def doc_lines(text):
    return len(text.split("\n")) - int(text.endswith("\n"))


def size_stats(root, files):
    rows = []
    for f in files:
        text = read(os.path.join(root, f))
        if text is not None:
            rows.append((source_lines(text), f))
    lines = [n for n, _ in rows]
    count = len(rows)
    over_400 = sum(1 for n in lines if n > 400)
    return {"files": len(rows), "unreadable_files": len(files) - len(rows),
            "total_lines": sum(lines), "average_lines": round(sum(lines) / count, 1) if count else None,
            "up_to_250": sum(1 for n in lines if n <= 250), "from_251_to_400": sum(1 for n in lines if 250 < n <= 400),
            "over_400": over_400, "over_400_percent": round(100 * over_400 / count, 1) if count else None,
            "over_1000": sum(1 for n in lines if n > 1000),
            "largest": [{"lines": n, "path": f} for n, f in sorted(rows, reverse=True)[:15]]}


def link_targets(text):
    text = INLINE_CODE.sub("", CODE_FENCE.sub("", text))
    for raw in INLINE_LINK.findall(text) + REF_LINK.findall(text):
        target = unquote(raw.strip("<>").split("#")[0].split("?")[0])
        if target and not re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I):
            yield raw, target


def with_folders(paths):
    return {"."} | set(paths) | {f.rsplit("/", i)[0] for f in paths for i in range(1, f.count("/") + 1)}


def live_links(root, files, symlinks):
    """Tracked links whose index text names a tracked path. A dangling link is not a valid link target."""
    known, live = with_folders(files + symlinks), []
    for link in symlinks:
        target = git(root, "cat-file", "blob", ":" + link)
        if not target or target.startswith("/"):
            continue
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(link), target))
        if resolved in known:
            live.append(link)
    return live


def doc_stats(root, docs, all_files, whole_repo):
    known = with_folders(all_files)
    rows, broken, blocks, unreadable, linked = [], [], collections.defaultdict(set), 0, set()
    for doc in docs:
        text = read(os.path.join(root, doc))
        if text is None:
            unreadable += 1
            continue
        rows.append((doc_lines(text), doc))
        for raw, target in link_targets(text):
            base = "" if target.startswith("/") else os.path.dirname(doc)
            resolved = os.path.normpath(os.path.join(base, target.lstrip("/"))).replace(os.sep, "/")
            if resolved not in known:
                broken.append({"doc": doc, "link": raw})
            # A link to a folder reaches the README a reader sees there. A link to itself does not count.
            if resolved != doc:
                linked.update((resolved, resolved + "/README.md"))
        for block in re.split(r"\n\s*\n", CODE_FENCE.sub("", text)):
            block = " ".join(block.split())
            if len(block) >= 200 and not block.startswith("|"):
                blocks[block].add(doc)
    pairs = collections.Counter(tuple(sorted(found)) for found in blocks.values() if len(found) > 1)
    # A unit's guides may be linked from outside it, so the list is measured for the whole repository only.
    unlinked = sorted(f for _, f in rows if "/" in f and f not in linked) if whole_repo else None
    return {"files": len(rows), "unreadable_files": unreadable, "over_200_count": sum(1 for n, _ in rows if n > 200),
            "over_200_lines": [{"lines": n, "path": f} for n, f in sorted(rows, reverse=True) if n > 200][:25],
            "folders": dict(collections.Counter(os.path.dirname(f) or "." for _, f in rows).most_common(30)),
            "broken_local_links": broken[:40], "broken_local_link_count": len(broken),
            # Root files are entry points; any other guide no document links to is hidden from an agent.
            "unlinked_documents": None if unlinked is None else unlinked[:40],
            "unlinked_document_count": None if unlinked is None else len(unlinked),
            "documents_sharing_paragraphs": [{"docs": list(k), "paragraphs": v} for k, v in pairs.most_common(15)]}


def layout_stats(root, files):
    """The repository root and the plans folder: loose root files, and plans filed by domain with a status."""
    root_files = [f for f in files if "/" not in f]
    folders = sorted({f.split("/")[0] for f in files if "/" in f})
    plans = [f for f in files if f.startswith("plans/") and f.endswith(".md")
             and f not in ("plans/README.md", "plans/PLAN_RULES.md")]
    texts = [(f, read(os.path.join(root, f))) for f in plans]
    without_status = [f for f, text in texts if text is not None and not STATUS_LINE.search(text)]
    # plans/<domain>/<subdomain>/<plan>.md has three slashes.
    not_by_domain = [f for f in plans if f.count("/") < 3]
    return {"root": {"files": len(root_files), "folders": folders,
                     "other_files": [f for f in root_files if not (ROOT_FILE.match(f) or CONFIG_FILE.search(f))][:40]},
            "plans": {"folder": any(f.startswith("plans/") for f in files), "rules_file": "plans/PLAN_RULES.md" in files,
                      "index": "plans/README.md" in files, "plans": len(plans),
                      "unreadable": sum(1 for _, text in texts if text is None),
                      "not_by_domain_count": len(not_by_domain), "not_by_domain": not_by_domain[:20],
                      "without_status_count": len(without_status), "without_status": without_status[:20],
                      "other_plan_folders": [d for d in folders if PLAN_FOLDER.match(d)]}}


def ui_stats(root, kept, files, forms, build_tests):
    """Screens: hard-coded colours outside the theme, and design rules that the entry files route to."""
    screens = [f for f in kept if os.path.splitext(f)[1].lower() in SCREEN_EXT
               and f not in build_tests and not is_test_file(f) and ".stories." not in f]
    screens.extend(forms)
    colours, unreadable = collections.Counter(), 0
    for f in screens:
        text = read(os.path.join(root, f))
        if text is None:
            unreadable += 1
        elif hits := len(COLOUR.findall(VAR_DECL.sub("", text))):
            colours[f] = hits
    design = [f for f in files if DESIGN_DOC.search(f) and not f.startswith("plans/")]
    entry = [(f, read(os.path.join(root, f))) for f in ("AGENTS.md", "CLAUDE.md") if f in files]
    routed = any(posixpath.normpath(posixpath.join("" if t.startswith("/") else posixpath.dirname(f), t.lstrip("/"))) in design
                 for f, text in entry if text for _, t in link_targets(text))
    # A shared theme often sits outside a --path unit, so it is looked for in the whole repository.
    theme = [f for f in files if THEME_PATH.search(f) and f not in build_tests and not is_test_file(f)
             and not {p.lower() for p in f.split("/")[:-1]} & SKIP_DIRS
             and os.path.splitext(f)[1].lower() in SCREEN_EXT | {".ts", ".js", ".json"}]
    in_unit = set(kept)
    theme.sort(key=lambda f: f not in in_unit)  # the unit's own theme files first
    return {"screen_files": len(screens), "theme_file_count": len(theme), "theme_files": theme[:20],
            "files_with_hardcoded_colours": len(colours), "hardcoded_colours": sum(colours.values()),
            "top_colour_files": dict(colours.most_common(10)), "unreadable": unreadable,
            "design_docs": design[:20], "entry_file_links_design_doc": routed}


def agent_files(root, files, symlinks):
    # Link text comes from the index copy, so a folder link on disk cannot redirect the read.
    result = [{"path": f, "symlink_to": git(root, "cat-file", "blob", ":" + f)} for f in symlinks
              if os.path.basename(f) in ("AGENTS.md", "CLAUDE.md")]
    for f in files:
        if os.path.basename(f) in ("AGENTS.md", "CLAUDE.md"):
            text = read(os.path.join(root, f))
            if text is None:
                result.append({"path": f, "readable": False})
                continue
            result.append({"path": f, "lines": doc_lines(text), "links": sum(1 for _ in link_targets(text)),
                           "table_rows": sum(1 for line in text.split("\n") if line.startswith("|"))})
    return result


def repo_state(root):
    remotes = (git(root, "remote") or "").split()
    remote = "origin" if "origin" in remotes else (remotes[0] if remotes else None)
    url = git(root, "remote", "get-url", remote) if remote else None
    # Only hosted URLs give a name; userinfo (tokens, user names) and local paths never reach the output.
    hosted = re.match(r"^(?:[a-z][a-z0-9+.-]*://(?:[^/@]*@)?[^/]+/|[\w.-]+@[\w.-]+:)(.+?)(?:\.git)?/?$", url or "", re.I)
    # Accept only an owner/name pair: a longer path can hold a server folder or a user name.
    match = hosted if hosted and re.fullmatch(r"[\w.-]+/[\w.-]+", hosted.group(1)) else None
    upstream = git(root, "rev-list", "--count", "HEAD..@{upstream}")
    shallow = git(root, "rev-parse", "--is-shallow-repository")
    return remote, {"name": match.group(1) if match else os.path.basename(root), "remote": remote,
                    "commit": git(root, "rev-parse", "--short", "HEAD"), "branch": git(root, "branch", "--show-current"),
                    # git status can run repository-configured filters, so it is never called.
                    "uncommitted_changes": None,
                    "commits_behind_upstream": int(upstream) if upstream else None,
                    "shallow_clone": None if shallow is None else shallow == "true"}


def branch_stats(root, remote, shallow):
    """Remote branches as this clone last fetched them. Null when they cannot be measured."""
    head = git(root, "symbolic-ref", "--short", f"refs/remotes/{remote}/HEAD") if remote else None
    if not head or shallow:
        reason = "no remote" if not remote else "shallow clone" if shallow else f"{remote}/HEAD not set"
        return {"measured": False, "reason": reason}
    merged_out = git(root, "branch", "-r", "--merged", head)
    refs = git(root, "for-each-ref", f"refs/remotes/{remote}", "--format=%(refname:short)\t%(committerdate:unix)")
    if merged_out is None or refs is None:  # for example, HEAD names a branch this clone no longer has
        return {"measured": False, "reason": f"{head} could not be read"}
    merged = {b.strip() for b in merged_out.split("\n")}
    now, rows = time.time(), []
    for line in refs.split("\n"):
        name, _, stamp = line.partition("\t")
        if stamp and name not in (remote, f"{remote}/HEAD", head):
            rows.append({"name": name[len(remote) + 1:], "days_since_last_commit": int(now - int(stamp)) // 86400,
                         "merged_into_default": name in merged})
    return {"measured": True, "default_branch": head[len(remote) + 1:], "other_branches": len(rows),
            "name_prefixes": dict(collections.Counter(r["name"].split("/")[0] if "/" in r["name"] else "(none)" for r in rows).most_common(15)),
            "no_commit_for_30_days": sum(1 for r in rows if r["days_since_last_commit"] > 30),
            "merged_but_not_deleted": sum(1 for r in rows if r["merged_into_default"]),
            "branches": sorted(rows, key=lambda r: -r["days_since_last_commit"])[:40]}


def main(argv):
    args = argv[1:]
    if GIT is None:
        print("measure.py: git was not found in an absolute PATH folder.", file=sys.stderr)
        return 2
    if any(a.startswith("--") and a != "--path" for a in args):
        print(__doc__, file=sys.stderr)
        return 2
    flag = args.index("--path") if "--path" in args else None
    raw = args[flag + 1] if flag is not None and flag + 1 < len(args) else None
    unit = posixpath.normpath(raw.replace("\\", "/")).strip("/") if raw else ""
    unit = "" if unit == "." else unit
    root = git(os.path.abspath(args[0]), "rev-parse", "--show-toplevel") if args and flag != 0 else None
    if root is None or (flag is not None and raw is None) or (raw and (raw.startswith(("/", "\\")) or unit.startswith(".."))):
        print(__doc__, file=sys.stderr)
        return 2
    root = os.path.realpath(root)
    files, symlinks = tracked(root)
    in_unit = [f for f in files if not unit or f == unit or f.startswith(unit + "/")]
    if unit and not in_unit:
        print(f"measure.py: no tracked files under '{unit}'.", file=sys.stderr)
        return 2
    in_scope = [f for f in in_unit if not ({p.lower() for p in f.split("/")[:-1]} & SKIP_DIRS)]
    kept = [f for f in in_scope if not SKIP_FILE.search(f) and not is_generated_dart(root, f)]
    build_tests, build_files, projects = build_scope(root, files, kept, read)
    generated, forms, guards = set(), [], []
    for f in kept:
        ext = posixpath.splitext(f)[1].lower()
        if ext in NATIVE | MANAGED:
            header = read(os.path.join(root, f), limit=2048) or ""
            if GENERATED.search(header):
                generated.add(f)
            elif f in build_tests or is_test_file(f):
                if re.search(r"^[ \t]*#[ \t]*error\b", header, re.M):
                    guards.append(f)
            elif ext in {".cs", ".vb"} and FORM.search(header):
                forms.append(f)
    kept = [f for f in kept if f not in generated]
    # Checks count only inside the unit, plus root files and CI or hook folders that serve every unit.
    shared = {f for f in files if "/" not in f or f.startswith((".github/", ".husky/", ".githooks/", ".azure/", ".azuredevops/")) or f == "docs/CODEOWNERS"}
    signal_files = set(in_scope) | shared
    if projects:
        signal_files = {f for f in signal_files if not f.lower().endswith(PROJECTS)
                        and posixpath.basename(f) not in ("Directory.Build.props", "Directory.Build.targets",
                                                        "Directory.Packages.props")}
    source = [f for f in kept if os.path.splitext(f)[1].lower() in SOURCE_EXT]
    tests = [f for f in source if is_test_file(f) or f in build_tests]
    excluded = set(tests)
    config = [f for f in source if f not in excluded and CONFIG_FILE.search(f)]
    excluded.update(config)
    production = [f for f in source if f not in excluded]
    folders = collections.Counter("/".join(f.split("/")[:4]) if f.count("/") >= 4 else os.path.dirname(f) or "." for f in production)
    remote, state = repo_state(root)
    framework, _ = load_framework()
    print(json.dumps({
        "repository": state, "unit": unit or "repository", "tracked_files": len(in_unit),
        "measurementVersion": framework["measurementVersion"],
        "unclassified_extensions": dict(collections.Counter(
            posixpath.splitext(f)[1].lower() or "(none)" for f in kept
            if posixpath.splitext(f)[1].lower() not in SOURCE_EXT | SCREEN_EXT | {".md"}).most_common(40)),
        "exclusions": {"ignored_directories": len(in_unit) - len(in_scope), "generated_markers": len(generated),
                       "filename_or_dart_rule": len(in_scope) - len(kept) - len(generated)},
        "excluded_as_generated_or_vendored": len(in_unit) - len(kept), "config_source_files": len(config),
        "production_source": size_stats(root, production),
        "test_source": {"files": len(tests), "compiler_guards": guards[:20],
                        "ratio_to_production": round(len(tests) / len(production), 2) if production else None,
                        "top_folders": dict(collections.Counter(f.split("/")[0] for f in tests).most_common(10))},
        "structure": {"production_files_by_folder": dict(folders.most_common(60)),
                      "catch_all_folder_names": dict(collections.Counter(p for f in production for p in f.split("/")[:-1] if p.lower() in CATCH_ALL))},
        "documents": doc_stats(root, [f for f in kept if f.lower().endswith(".md")], files + live_links(root, files, symlinks), not unit),
        "agent_files": agent_files(root, kept, symlinks),
        "ci": ci_stats(root, files, read),
        "signals": signals(root, sorted(signal_files | build_files), read, git, projects),
        "layout": layout_stats(root, files),
        "ui": ui_stats(root, kept, files, forms, build_tests),
        "branches": branch_stats(root, remote, state["shallow_clone"]),
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
