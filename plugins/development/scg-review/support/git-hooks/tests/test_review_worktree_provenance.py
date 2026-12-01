"""A reusable approval must belong to the repository receiving the merge."""
from __future__ import annotations

import json
import os
import unittest
from unittest import mock

import test_review_reliability as reliability


class ReviewWorktreeProvenanceTest(unittest.TestCase):
    def setUp(self):
        self.hooks = reliability.ReviewReliabilityTest(methodName="runTest")
        self.hooks.setUp()
        self.addCleanup(self.hooks.doCleanups)

    def test_path_only_receipt_still_approves_its_exact_staged_commit(self):
        fixture = self.hooks.fixture
        self.hooks.install_hooks()
        approved = fixture.approve()
        self.assertEqual(approved.returncode, 0, approved.stderr)
        receipt, = fixture.state_dir().glob("*.review.json")
        state = json.loads(receipt.read_text())
        del state["git_repository_id"]
        receipt.write_text(json.dumps(state))
        fixture.git("commit", "-m", "test: legacy direct review")

    def moved_repository_merge(self, stable):
        """Given reviewed incoming commits, When the main folder moves and worktrees are repaired."""
        fixture = self.hooks.fixture
        self.hooks.set_merge_reuse(stable_repository_id=stable)
        self.hooks.prepare_reviewed_merge(linked=True)
        moved = fixture.repo.with_name("renamed repo")
        fixture.repo.rename(moved)
        with mock.patch.object(fixture, "repo", moved):
            fixture.git("worktree", "repair")
            self.assertEqual(fixture.git("-C", str(moved.with_name("linked topic")), "rev-parse",
                                         "--is-inside-work-tree").stdout.strip(), "true")
            return fixture.helper("status").stdout, self.hooks.run_git("commit", "-m", "Merge other")

    def test_folder_move_reuses_receipts_by_stable_repository_id(self):
        status, done = self.moved_repository_merge(stable=True)
        self.assertIn("Review state: merge carry-over", status)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_folder_move_without_stable_repository_id_needs_review(self):
        status, done = self.moved_repository_merge(stable=False)
        self.assertIn("merge carry-over refused", status)
        self.assertNotEqual(done.returncode, 0, done.stdout + done.stderr)

    def removed_worktree_merge(self, stable):
        """Given receipts written in a linked worktree, When that worktree is removed before the merge."""
        fixture = self.hooks.fixture
        self.hooks.set_merge_reuse(stable_repository_id=stable)
        self.hooks.prepare_reviewed_merge(linked=True)
        fixture.git("worktree", "remove", "--force", str(fixture.repo.parent / "linked topic"))
        return fixture.helper("status").stdout

    def test_receipt_in_stable_store_survives_worktree_removal(self):
        self.assertIn("Review state: merge carry-over", self.removed_worktree_merge(stable=True))
        done = self.hooks.run_git("commit", "-m", "Merge other")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_worktree_removal_without_stable_store_needs_review(self):
        self.assertIn("merge carry-over refused", self.removed_worktree_merge(stable=False))

    @unittest.skipIf(os.name == "nt" or os.geteuid() == 0, "needs POSIX permissions as a normal user")
    def test_approve_with_read_only_common_dir_warns_without_traceback(self):
        fixture = self.hooks.fixture
        self.hooks.set_merge_reuse(stable_repository_id=True)
        fixture.git("commit", "-m", "test: initial fixture")
        linked = fixture.repo.parent / "linked"
        fixture.git("worktree", "add", "-b", "linked", str(linked))
        (linked / "file.txt").write_text("linked\n")
        common = fixture.repo / ".git"
        common.chmod(0o555)
        self.addCleanup(common.chmod, 0o755)
        with mock.patch.object(fixture, "repo", linked):
            fixture.git("add", "file.txt")
            approved = fixture.approve()
        self.assertEqual(approved.returncode, 0, approved.stderr)
        self.assertIn("Warning: cannot create or read a valid repository ID file", approved.stderr)
        self.assertNotIn("Traceback", approved.stderr)
        self.assertFalse((common / "scg-repository-id").exists())

    def test_stable_repository_id_is_created_once_and_recorded(self):
        fixture = self.hooks.fixture
        self.hooks.set_merge_reuse(stable_repository_id=True)
        for _ in range(2):
            self.assertEqual(fixture.approve().returncode, 0)
        id_file = fixture.repo / ".git/scg-repository-id"
        repository = id_file.read_text().strip()
        receipt, = fixture.state_dir().glob("*.review.json")
        copy, = (fixture.home / ".cache/scg-agent-git-hooks/reviews/repo" / repository).glob("*.review.json")
        self.assertEqual(json.loads(receipt.read_text())["scg_repository_id"], repository)
        self.assertEqual(copy.read_bytes(), receipt.read_bytes())

    def test_foreign_clone_with_stable_repository_id_is_still_blocked(self):
        self.hooks.set_merge_reuse(stable_repository_id=True)
        self.assertEqual(self.hooks.fixture.approve().returncode, 0)
        self.test_reusing_checkout_path_does_not_reuse_foreign_repository_receipts()
        fixture = self.hooks.fixture
        ids = {(path / ".git/scg-repository-id").read_text() for path in
               (fixture.repo, fixture.repo.parent / "original checkout")}
        self.assertEqual(len(ids), 2)

    def test_reusing_checkout_path_does_not_reuse_foreign_repository_receipts(self):
        fixture = self.hooks.fixture
        git = fixture.git
        git("commit", "-m", "test: initial fixture")
        self.hooks.install_hooks()
        fork = fixture.repo.parent / "other checkout"
        git("clone", str(fixture.repo), str(fork))
        with mock.patch.object(fixture, "repo", fork):
            git("config", "user.name", "Test User")
            git("config", "user.email", "test@example.invalid")
            self.hooks.install_hooks()
            receipt = self.hooks.reviewed_commit("other.txt", "reviewed elsewhere\n", "codex")
        git("fetch", str(fork), "main:refs/heads/other")
        fork.rename(fork.with_name("original checkout"))
        git("worktree", "add", "-b", "linked", str(fork))
        git("merge", "--no-ff", "--no-commit", "other")

        state = json.loads(receipt.read_text())
        for legacy in (False, True):
            with self.subTest(legacy=legacy):
                if legacy:
                    del state["git_repository_id"]
                    receipt.write_text(json.dumps(state))
                done = self.hooks.run_git("commit", "-m", "Merge other")
                self.assertNotEqual(done.returncode, 0, done.stdout + done.stderr)
                self.assertIn("blocked this commit", done.stderr)
