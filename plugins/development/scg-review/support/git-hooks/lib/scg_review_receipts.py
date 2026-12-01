"""Read review receipts and prove when a prepared merge can reuse them."""
from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatchcase
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
from typing import Any
import uuid


REVIEW_ROOT = Path.home() / ".cache" / "scg-agent-git-hooks" / "reviews"
ALLOW_DECISIONS = {"ALL_CLEAR", "PROCEED_WITH_NOTES"}
STATE_VERSION = 3
NO_MERGE = "no prepared merge"
REPOSITORY_ID_FILE = "scg-repository-id"
SAFE_MERGE_ATTRIBUTES = {b"unspecified", b"set", b"unset", b"text", b"binary"}


@dataclass(frozen=True)
class MergeReuse:
    """Optional `merge_reuse` switches. The defaults keep the original rules."""
    reuse_any_age_receipts: bool = False
    allow_clean_overlap: bool = False
    overlap_review_paths: tuple[str, ...] = ()
    own_receipt_ttl_seconds: int | None = None
    patch_id_reuse: bool = False
    stable_repository_id: bool = False


def merge_reuse_settings(raw: Any) -> MergeReuse:
    """Parse the config block strictly; an unknown or invalid value is an error."""
    if raw is None:
        return MergeReuse()
    if not isinstance(raw, dict):
        raise ValueError("merge_reuse must be a JSON object")
    unknown = set(raw) - set(MergeReuse.__dataclass_fields__)
    if unknown:
        raise ValueError(f"unknown merge_reuse keys: {', '.join(sorted(unknown))}")
    patterns = raw.get("overlap_review_paths", [])
    if not isinstance(patterns, list) or not all(isinstance(p, str) and p for p in patterns):
        raise ValueError("overlap_review_paths must be a list of non-empty glob patterns")
    for key in ("reuse_any_age_receipts", "allow_clean_overlap", "patch_id_reuse", "stable_repository_id"):
        if type(raw.get(key, False)) is not bool:
            raise ValueError(f"{key} must be true or false")
    if raw.get("patch_id_reuse", False):
        raise ValueError("patch_id_reuse is not available yet; set it to false")
    own_ttl = raw.get("own_receipt_ttl_seconds")
    if own_ttl is not None and (type(own_ttl) is not int or not 1 <= own_ttl <= 7 * 86400):
        raise ValueError("own_receipt_ttl_seconds must be between 1 and 604800")
    return MergeReuse(
        reuse_any_age_receipts=raw.get("reuse_any_age_receipts", False),
        allow_clean_overlap=raw.get("allow_clean_overlap", False),
        overlap_review_paths=tuple(patterns),
        own_receipt_ttl_seconds=own_ttl,
        stable_repository_id=raw.get("stable_repository_id", False),
    )


def repo_identity(root: str) -> str:
    return hashlib.sha256(root.encode("utf-8")).hexdigest()


def state_path(repo_id: str, tree: str, base_commit: str | None) -> Path:
    return REVIEW_ROOT / repo_id / f"{tree}.{base_commit or 'unborn'}.review.json"


def uuid_state_path(repository_uuid: str, tree: str, base_commit: str | None) -> Path:
    return REVIEW_ROOT / "repo" / repository_uuid / f"{tree}.{base_commit or 'unborn'}.review.json"


def _load_state(path: Path) -> list[tuple[Path, dict[str, Any], str]]:
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return [(path, {}, f"cannot read receipt: {exc}")]
    if not isinstance(state, dict):
        return [(path, {}, "receipt is not a JSON object")]
    return [(path, state, "loaded")]


def load_candidate_states(info: dict[str, Any]) -> list[tuple[Path, dict[str, Any], str]]:
    return _load_state(state_path(info["repo_id"], info["tree"], info["base_commit"]))


def state_is_valid(
    state: dict[str, Any],
    info: dict[str, Any],
    lanes: list[str],
    ttl_seconds: int | None,
    *,
    match_branch: bool = True,
    match_root: bool = True,
) -> tuple[bool, str]:
    if state.get("version") != STATE_VERSION:
        return False, f"state version {state.get('version')!r} is not supported"
    if match_root and state.get("repo_root") != info["repo_root"]:
        return False, "repo root mismatch"
    if match_root and state.get("repo_id") != info["repo_id"]:
        return False, "repo id mismatch"
    branch = state.get("branch")
    if not isinstance(branch, str) or not branch or (match_branch and branch != info["branch"]):
        return False, "branch mismatch"
    if state.get("tree") != info["tree"]:
        return False, "tree mismatch"
    if "base_commit" not in state or state["base_commit"] != info["base_commit"]:
        return False, "base commit mismatch"
    decision = state.get("decision")
    if not isinstance(decision, str) or decision not in ALLOW_DECISIONS or state.get("approved") is not True:
        return False, f"decision {decision!r} is not approved"
    try:
        created_at = int(state.get("created_at_epoch"))
    except (TypeError, ValueError, OverflowError):
        return False, "created_at_epoch missing or invalid"
    if ttl_seconds is not None and int(time.time()) - created_at > ttl_seconds:
        return False, "review state expired"
    passes = state.get("passes")
    if not isinstance(passes, dict):
        return False, "passes missing or invalid"
    if set(passes) != set(lanes):
        return False, "recorded review lanes do not match required lanes"
    if any(not isinstance(model, str) or not model.strip() for model in passes.values()):
        return False, "one or more recorded review models are empty or invalid"
    return True, "ok"


def _git_bytes(*args: str, env: dict[str, str] | None = None) -> bytes:
    return subprocess.check_output(
        ["git", "--no-replace-objects", *args], env=env, stderr=subprocess.PIPE,
    )


def _git_path(*args: str) -> Path:
    return Path(os.fsdecode(_git_bytes("rev-parse", *args).rstrip(b"\r\n")))


def git_repository_id(common_dir: Path | None = None) -> str:
    path = common_dir if common_dir is not None else _git_path("--git-common-dir").resolve()
    identity = path.stat()
    return repo_identity(f"{path}\0{identity.st_dev}\0{identity.st_ino}")


def repository_uuid(common_dir: Path | None = None, *, create: bool = False) -> str | None:
    """Return the random repository ID kept in the Git common dir; None if absent or invalid."""
    path = (common_dir if common_dir is not None else _git_path("--git-common-dir").resolve()) / REPOSITORY_ID_FILE
    if create:
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
            with os.fdopen(fd, "w", encoding="ascii") as handle:
                handle.write(f"{uuid.uuid4()}\n")
        except FileExistsError:
            pass
        except OSError:
            return None
    try:
        text = path.read_text(encoding="ascii").strip()
        return text if str(uuid.UUID(text)) == text else None
    except (OSError, UnicodeError, ValueError):
        return None


def _changed_paths(left: str, right: str) -> set[bytes]:
    output = _git_bytes(
        "diff-tree", "-r", "--name-only", "-z", "--no-renames", "--no-relative",
        "--no-ext-diff", "--no-textconv", "--ignore-submodules=none", left, right, "--",
    )
    return set(output.split(b"\0")) - {b""}


def _receipt_scopes(info: dict[str, Any], common_dir: Path) -> list[dict[str, str]]:
    scopes = [{"repo_root": info["repo_root"], "repo_id": info["repo_id"]}]
    git_env_vars = set(_git_bytes("rev-parse", "--local-env-vars").decode("ascii").split())
    env = {key: value for key, value in os.environ.items() if key not in git_env_vars}
    for record in _git_bytes("worktree", "list", "--porcelain", "-z").split(b"\0\0"):
        name, _, attributes = record.partition(b"\0")
        if not name.startswith(b"worktree ") or b"bare" in attributes.split(b"\0"):
            continue
        root = os.fsdecode(name.removeprefix(b"worktree "))
        if root == info["repo_root"]:
            continue
        try:
            path = _git_bytes("-C", root, "rev-parse", "--path-format=absolute", "--git-common-dir", env=env)
        except subprocess.CalledProcessError:
            continue
        if Path(os.fsdecode(path.rstrip(b"\r\n"))).resolve() == common_dir:
            scopes.append({"repo_root": root, "repo_id": repo_identity(root)})
    return scopes


def _merge_config_problem() -> str | None:
    """Refuse a proof when Git config can change how merges are computed."""
    configured = subprocess.run(
        ["git", "config", "--get-regexp", r"^merge\..*\.driver$|^merge\.default$|^attr\.tree$"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.split()
    if b"attr.tree" in configured[0::2]:
        return "attr.tree is set"
    return "a merge driver is configured" if configured else None


def _merge_attribute_problem(paths: set[bytes], tree: str) -> str | None:
    """Refuse a non-standard merge attribute in the result tree or the worktree view."""
    if not paths:
        return None
    for source in ([f"--source={tree}"], []):
        output = subprocess.run(
            ["git", "--no-replace-objects", "check-attr", "--stdin", "-z", *source, "merge"],
            input=b"\0".join(sorted(paths)) + b"\0", stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            check=True).stdout.split(b"\0")
        if any(value not in SAFE_MERGE_ATTRIBUTES for value in output[2::3]):
            return "a merge attribute selects a non-standard merge driver"
    return None


def _mechanical_merge_problem(
    left: str, right: str, tree: str, reuse: MergeReuse, config_problem: str | None,
) -> str | None:
    """Return why `tree` is not Git's own conflict-free merge of two commits, or None."""
    bases = _git_bytes("merge-base", "--all", left, right).decode("ascii").split()
    if len(bases) != 1:
        return "the merge does not have exactly one merge base"
    left_paths, right_paths = _changed_paths(bases[0], left), _changed_paths(bases[0], right)
    overlap = left_paths & right_paths
    if overlap and not reuse.allow_clean_overlap:
        return "both sides changed the same paths"
    driver = config_problem or _merge_attribute_problem(left_paths | right_paths, tree)
    if driver:
        return driver
    merged = subprocess.run(["git", "--no-replace-objects", "merge-tree", "--write-tree", left, right],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if merged.returncode != 0:
        return "Git cannot merge the two sides without conflicts"
    if merged.stdout.split(b"\n", 1)[0].decode("ascii") != tree:
        return "the result is not Git's mechanical merge of its parents"
    # A path that differs from both parents (including a rename target) is a combined result.
    combined = overlap | (_changed_paths(left, tree) & _changed_paths(right, tree))
    for path in sorted(os.fsdecode(item) for item in combined):
        if any(fnmatchcase(path, pattern) for pattern in reuse.overlap_review_paths):
            return f"both sides changed {path}, which overlap_review_paths always sends to review"
    return None


def _legacy_merge_problem(head: str, incoming: str, base: str, tree: str) -> str | None:
    branch_paths = _changed_paths(base, incoming)
    if not branch_paths.isdisjoint(_changed_paths(base, head)):
        return "both sides changed the same paths"
    if not _changed_paths(head, tree).issubset(branch_paths):
        return "the staged tree changes a path the incoming branch did not change"
    if not branch_paths.isdisjoint(_changed_paths(incoming, tree)):
        return "the staged tree changes the incoming version of a path"
    return None


def reusable_merge(
    info: dict[str, Any], lanes: list[str], ttl_seconds: int, reuse: MergeReuse = MergeReuse(),
) -> tuple[str | None, str]:
    """Return (reviewed incoming parent, "ok") for an exact staged merge, else (None, reason)."""
    head = info["base_commit"]
    if not head:
        return None, NO_MERGE
    try:
        merge_head = _git_path("--git-path", "MERGE_HEAD")
        if not merge_head.exists():
            return None, NO_MERGE
        incoming_raw = merge_head.read_bytes().strip()
        if len(incoming_raw) != len(head) or not re.fullmatch(rb"[a-f0-9]+", incoming_raw):
            return None, "the merge does not have exactly one incoming parent (octopus merge)"
        incoming = incoming_raw.decode("ascii")
        common_dir = _git_path("--git-common-dir").resolve()
        repository = repository_uuid(common_dir) if reuse.stable_repository_id else None
        scopes = _receipt_scopes(info, common_dir)
        if _block_recorded(info["tree"], head, scopes, repository):
            return None, "a BLOCK review exists for the staged tree"
        if (_git_bytes("rev-parse", "--is-shallow-repository").strip() != b"false"
                or os.environ.get("GIT_GRAFT_FILE")
                or _git_path("--git-path", "info/grafts").exists()):
            return None, "shallow history or grafts"
        bases = _git_bytes("merge-base", "--all", head, incoming).decode("ascii").split()
        if len(bases) != 1:
            return None, "the merge does not have exactly one merge base"
        staged_tree = info["tree"]
        mechanical = reuse.allow_clean_overlap or reuse.reuse_any_age_receipts
        config_problem = _merge_config_problem() if mechanical else None
        problem = (_mechanical_merge_problem(head, incoming, staged_tree, reuse, config_problem)
                   if reuse.allow_clean_overlap
                   else _legacy_merge_problem(head, incoming, bases[0], staged_tree))
        if problem:
            return None, problem

        # Include every incoming commit, including the side of any nested merge.
        # A receipt for a merge commit records its first parent as its base.
        history = _git_bytes("log", "--no-show-signature", "--no-decorate", "--format=%H %T %P",
                             f"{head}..{incoming}", "--").decode("ascii").splitlines()
        if not history:
            return None, "the merge brings in no commits"
        repository_id = git_repository_id(common_dir)
        # A receipt binds an exact tree and base, so its age does not change what was reviewed.
        receipt_ttl = None if reuse.reuse_any_age_receipts else (reuse.own_receipt_ttl_seconds or ttl_seconds)
        for entry in history:
            commit, tree, *parents = entry.split()
            if not parents:
                return None, f"incoming root commit {commit[:12]} needs a review"
            if _block_recorded(tree, parents[0], scopes, repository):
                return None, f"incoming commit {commit[:12]} has a BLOCK review"
            merge_problem = None
            if reuse.reuse_any_age_receipts and len(parents) > 2:
                return None, f"incoming commit {commit[:12]} is an octopus merge"
            if reuse.reuse_any_age_receipts and len(parents) == 2:
                merge_problem = _mechanical_merge_problem(*parents, tree, reuse, config_problem)
                if merge_problem is None:
                    continue
            if not _has_receipt({"tree": tree, "base_commit": parents[0]}, scopes, lanes,
                                receipt_ttl, repository_id, repository):
                return None, (f"incoming commit {commit[:12]} has no valid receipt"
                              + (f" ({merge_problem})" if merge_problem else ""))
        return incoming, "ok"
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        return None, f"a Git check failed: {type(exc).__name__}"


def _block_recorded(tree: str, base: str, scopes: list[dict[str, str]], repository: str | None) -> bool:
    """A BLOCK for this tree and base in any store of this repository wins over any approval."""
    paths = [state_path(scope["repo_id"], tree, base) for scope in scopes]
    if repository:
        paths.append(uuid_state_path(repository, tree, base))
    return any(status == "loaded" and state.get("decision") == "BLOCK"
               for path in paths for _, state, status in _load_state(path))


def _has_receipt(
    target: dict[str, Any], scopes: list[dict[str, str]], lanes: list[str], ttl_seconds: int | None,
    repository_id: str, repository: str | None,
) -> bool:
    if any(_approved_in_scope({**scope, **target}, lanes, ttl_seconds, repository_id) for scope in scopes):
        return True
    return repository is not None and any(
        status == "loaded"
        and state.get("scg_repository_id") == repository
        and state_is_valid(state, target, lanes, ttl_seconds, match_branch=False, match_root=False)[0]
        for _, state, status in _load_state(uuid_state_path(repository, target["tree"], target["base_commit"]))
    )


def _approved_in_scope(
    info: dict[str, Any], lanes: list[str], ttl_seconds: int | None,
    repository_id: str,
) -> bool:
    return any(
        status == "loaded"
        and state.get("git_repository_id") == repository_id
        and state_is_valid(state, info, lanes, ttl_seconds, match_branch=False)[0]
        for _, state, status in load_candidate_states(info)
    )
