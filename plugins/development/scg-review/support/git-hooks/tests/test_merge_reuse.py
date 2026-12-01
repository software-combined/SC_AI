"""Given/When/Then cases for the opt-in merge_reuse rules."""
from __future__ import annotations

import json
import subprocess
import time
import unittest

import test_review_gate as gate_fixture
import test_review_reliability as reliability

ALL_ON = {"reuse_any_age_receipts": True, "allow_clean_overlap": True, "stable_repository_id": True}


class MergeReuseTest(unittest.TestCase):
    def setUp(self):
        self.hooks = reliability.ReviewReliabilityTest(methodName="runTest")
        self.hooks.setUp()
        self.addCleanup(self.hooks.doCleanups)
        self.fixture = self.hooks.fixture
        self.git = self.fixture.git

    def start(self, **settings):
        self.git("commit", "-m", "test: initial fixture")
        self.hooks.install_hooks()
        self.hooks.set_merge_reuse(**settings)

    def write(self, name, text):
        path = self.fixture.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        self.git("add", "--", name)

    def reviewed(self):
        approved = self.fixture.helper("approve", *gate_fixture.LANE_ARGS)
        self.assertEqual(approved.returncode, 0, approved.stderr)
        self.git("commit", "-m", "test: reviewed change")

    def unreviewed_commit(self, name, text):
        self.write(name, text)
        self.git("commit", "--no-verify", "-m", f"test: unreviewed {name}")

    def status(self):
        return self.fixture.helper("status").stdout

    def assert_blocked(self, reason):
        refusal = [line for line in self.status().splitlines() if line.startswith("merge carry-over refused: ")]
        self.assertEqual(len(refusal), 1, refusal)
        self.assertIn(reason, refusal[0])
        done = self.hooks.run_git("commit", "-m", "Merge incoming")
        self.assertNotEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("blocked this commit", done.stderr)

    def assert_reused(self):
        self.assertIn("Review state: merge carry-over", self.status())
        done = self.hooks.run_git("commit", "-m", "Merge incoming")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def forged_staging_merge(self, forge):
        """Given an unreviewed commit placed on origin/staging by a local trick, When topic merges it."""
        self.start(**ALL_ON)
        self.git("switch", "-c", "topic")
        self.hooks.reviewed_commit("topic.txt", "topic\n", "codex")
        self.git("switch", "-c", "staging", "main")
        self.unreviewed_commit("staging.txt", "not reviewed\n")
        forge()
        self.git("switch", "topic")
        self.git("merge", "--no-ff", "--no-commit", "origin/staging")
        self.assert_blocked("has no valid receipt")

    def test_forged_update_ref_gives_no_trust(self):
        self.forged_staging_merge(lambda: self.git(
            "update-ref", "-m", "update by push", "refs/remotes/origin/staging", "staging"))

    def test_local_pushurl_push_gives_no_trust(self):
        def push():
            parent = self.fixture.repo.parent
            for name in ("remote.git", "decoy.git"):
                self.git("init", "--bare", "-b", "main", str(parent / name))
            self.git("remote", "add", "origin", str(parent / "remote.git"))
            self.git("-c", f"remote.origin.pushurl={parent / 'decoy.git'}", "push", "origin", "staging:staging")
        self.forged_staging_merge(push)

    def test_invalid_settings_fail_closed(self):
        self.start()
        for settings, message in (
            ({"trusted_integration_refs": ["refs/remotes/origin/staging"]}, "unknown merge_reuse keys"),
            ({"patch_id_reuse": True}, "patch_id_reuse is not available"),
            ({"allow_clean_overlap": "yes"}, "true or false"),
            ({"own_receipt_ttl_seconds": 0}, "between 1 and 604800"),
            ({"unknown": 1}, "unknown merge_reuse keys"),
        ):
            with self.subTest(settings=settings):
                self.hooks.set_merge_reuse(**settings)
                done = self.fixture.helper("status")
                self.assertNotEqual(done.returncode, 0)
                self.assertIn(message, done.stderr)

    def test_absent_and_empty_block_give_the_same_decision(self):
        receipt = self.hooks.prepare_reviewed_merge()
        absent = self.status()
        self.hooks.set_merge_reuse()
        self.assertEqual(self.status(), absent)
        self.assertIn("Review state: merge carry-over", absent)
        data = json.loads(receipt.read_text())
        receipt.write_text(json.dumps({**data, "created_at_epoch": 1}))
        empty = self.status()
        config = self.fixture.home / ".config/scg-agent-git-hooks/config.json"
        config.write_text(json.dumps({k: v for k, v in json.loads(config.read_text()).items() if k != "merge_reuse"}))
        self.assertEqual(self.status(), empty)
        self.assertIn("has no valid receipt", empty)

    def test_old_receipts_are_reused_for_incoming_commits_only_when_on(self):
        receipt = self.hooks.prepare_reviewed_merge()
        data = json.loads(receipt.read_text())
        receipt.write_text(json.dumps({**data, "created_at_epoch": 1}))
        self.assertIn("has no valid receipt", self.status())
        self.hooks.set_merge_reuse(reuse_any_age_receipts=True)
        self.assert_reused()

    def test_own_receipt_ttl_extends_carry_over(self):
        receipt = self.hooks.prepare_reviewed_merge()
        data = json.loads(receipt.read_text())
        receipt.write_text(json.dumps({**data, "created_at_epoch": int(time.time()) - 100000}))
        self.assertIn("has no valid receipt", self.status())
        self.hooks.set_merge_reuse(own_receipt_ttl_seconds=3 * 86400)
        self.assert_reused()

    def test_untrusted_incoming_commit_still_needs_a_receipt(self):
        self.start(**ALL_ON)
        self.git("switch", "-c", "feature")
        self.unreviewed_commit("feature.txt", "not reviewed\n")
        self.git("switch", "main")
        self.hooks.reviewed_commit("main.txt", "main\n", "codex")
        self.git("merge", "--no-ff", "--no-commit", "feature")
        self.assert_blocked("has no valid receipt")

    def incoming_merge(self, *, hand_edit):
        """Given an integration branch with a receipt-less merge of two reviewed commits."""
        git = self.git
        self.start()
        git("switch", "-c", "integ")
        self.hooks.reviewed_commit("a.txt", "a\n", "codex")
        git("switch", "-c", "feature", "main")
        self.hooks.reviewed_commit("b.txt", "b\n", "claude-code")
        git("switch", "integ")
        git("merge", "--no-ff", "--no-verify", "-m", "Merge feature", "feature")
        if hand_edit:
            self.write("a.txt", "edited during the merge\n")
            git("commit", "--amend", "--no-verify", "--no-edit")
        git("switch", "main")
        self.hooks.reviewed_commit("main.txt", "main\n", "codex")
        git("merge", "--no-ff", "--no-commit", "integ")

    def test_mechanical_incoming_merge_is_accepted_only_when_on(self):
        self.incoming_merge(hand_edit=False)
        self.assertIn("has no valid receipt", self.status())
        self.hooks.set_merge_reuse(reuse_any_age_receipts=True)
        self.assert_reused()

    def test_hand_edited_incoming_merge_needs_review(self):
        self.incoming_merge(hand_edit=True)
        self.hooks.set_merge_reuse(reuse_any_age_receipts=True)
        self.assert_blocked("not Git's mechanical merge")

    def test_clean_overlap_is_reused_only_when_on(self):
        self.hooks.prepare_reviewed_merge(overlap=True)
        self.assertIn("both sides changed the same paths", self.status())
        self.hooks.set_merge_reuse(allow_clean_overlap=True)
        self.assert_reused()

    def test_overlap_review_paths_always_need_review(self):
        self.hooks.prepare_reviewed_merge(overlap=True)
        self.hooks.set_merge_reuse(allow_clean_overlap=True, overlap_review_paths=["*.md", "shared.*"])
        self.assert_blocked("both sides changed shared.txt, which overlap_review_paths")

    def test_rename_into_review_path_needs_review(self):
        self.start()
        self.write("a.txt", "one\ntwo\nthree\nfour\nfive\nsix\n")
        self.reviewed()
        self.git("switch", "-c", "other")
        (self.fixture.repo / "infra").mkdir()
        self.git("mv", "a.txt", "infra/a.txt")
        self.reviewed()
        self.git("switch", "main")
        self.write("a.txt", "one\ntwo\nthree\nfour\nfive\nchanged\n")
        self.reviewed()
        self.git("merge", "--no-ff", "--no-commit", "other")
        self.assertEqual((self.fixture.repo / "infra/a.txt").read_text().splitlines()[-1], "changed")
        self.hooks.set_merge_reuse(allow_clean_overlap=True, overlap_review_paths=["infra/*"])
        self.assert_blocked("both sides changed infra/a.txt")

    def test_rename_and_mode_change_merge_is_mechanical(self):
        self.start(allow_clean_overlap=True)
        self.write("r.txt", "one\ntwo\nthree\nfour\nfive\nsix\n")
        self.write("m.sh", "echo one\n")
        self.reviewed()
        self.git("switch", "-c", "other")
        self.git("mv", "r.txt", "moved.txt")
        (self.fixture.repo / "m.sh").chmod(0o755)
        self.git("update-index", "--chmod=+x", "m.sh")
        self.reviewed()
        self.git("switch", "main")
        self.write("r.txt", "changed\ntwo\nthree\nfour\nfive\nsix\n")
        self.write("m.sh", "echo two\n")
        self.reviewed()
        self.git("merge", "--no-ff", "--no-commit", "other")
        self.assert_reused()
        tree = self.git("ls-tree", "HEAD", "m.sh", "moved.txt", "r.txt").stdout
        self.assertIn("100755 blob", tree)
        self.assertNotIn("\tr.txt", tree)
        self.assertEqual(self.git("show", "HEAD:moved.txt").stdout.splitlines()[0], "changed")

    def test_merge_drivers_block_the_mechanical_proof(self):
        self.hooks.prepare_reviewed_merge(overlap=True)
        self.hooks.set_merge_reuse(allow_clean_overlap=True)
        self.git("config", "merge.custom.driver", "true")
        self.assert_blocked("a merge driver is configured")
        self.git("config", "--unset", "merge.custom.driver")
        attributes = self.fixture.repo / ".git/info/attributes"
        attributes.parent.mkdir(exist_ok=True)
        attributes.write_text("shared.txt merge=union\n")
        self.assert_blocked("non-standard merge driver")
        attributes.write_text("shared.txt merge=text\n")
        self.assert_reused()

    def test_worktree_attributes_and_attr_tree_block_the_proof(self):
        self.start(allow_clean_overlap=True)
        self.write("sub/s.txt", "one\ntwo\nthree\nfour\nfive\nsix\n")
        self.reviewed()
        self.git("switch", "-c", "other")
        self.write("sub/s.txt", "first\ntwo\nthree\nfour\nfive\nsix\n")
        self.reviewed()
        self.git("switch", "main")
        self.write("sub/s.txt", "one\ntwo\nthree\nfour\nfive\nlast\n")
        self.reviewed()
        self.git("merge", "--no-ff", "--no-commit", "other")
        untracked = self.fixture.repo / "sub/.gitattributes"
        untracked.write_text("* merge=union\n")
        self.assert_blocked("non-standard merge driver")
        untracked.unlink()
        blob = subprocess.run(["git", "hash-object", "-w", "--stdin"], input="* merge=union\n", text=True,
                              cwd=self.fixture.repo, env=self.fixture.env, capture_output=True, check=True)
        tree = subprocess.run(["git", "mktree"], input=f"100644 blob {blob.stdout.strip()}\t.gitattributes\n",
                              text=True, cwd=self.fixture.repo, env=self.fixture.env, capture_output=True,
                              check=True).stdout.strip()
        self.git("config", "attr.tree", tree)
        self.assert_blocked("attr.tree is set")
        self.git("config", "--unset", "attr.tree")
        self.assert_reused()

    def test_receipt_for_same_tree_with_another_first_parent_is_refused(self):
        """Given the reviewed tree of `other` on top of a different first parent."""
        first = self.hooks.prepare_reviewed_merge()
        self.hooks.set_merge_reuse(**ALL_ON)
        self.git("merge", "--abort")
        tree, parent = (self.git("rev-parse", ref).stdout.strip() for ref in ("other^{tree}", "other~1"))
        other_base = json.loads(first.read_text())["base_commit"]
        commit = self.git("commit-tree", tree, "-p", other_base, "-m", "test: same tree").stdout.strip()
        self.git("branch", "same-tree", commit)
        self.git("merge", "--no-ff", "--no-commit", "same-tree")
        self.assert_blocked("has no valid receipt")
        receipt = first.with_name(f"{tree}.{parent}.review.json")
        first.with_name(f"{tree}.{other_base}.review.json").write_bytes(receipt.read_bytes())
        self.assert_blocked("has no valid receipt")

    def test_block_in_any_store_wins_over_approval(self):
        self.hooks.set_merge_reuse(**ALL_ON)
        receipt = self.hooks.prepare_reviewed_merge(linked=True)
        self.assertIn("Review state: merge carry-over", self.status())
        data = json.loads(receipt.read_text())
        repository = (self.fixture.repo / ".git/scg-repository-id").read_text().strip()
        blocked = {**data, "decision": "BLOCK", "approved": False, "created_at_epoch": int(time.time())}
        stores = {
            "current worktree": self.fixture.state_dir() / receipt.name,
            "stable store": (self.fixture.home / ".cache/scg-agent-git-hooks/reviews/repo" / repository
                             / receipt.name),
        }
        for name, path in stores.items():
            with self.subTest(store=name):
                original = path.read_bytes() if path.exists() else None
                path.write_text(json.dumps(blocked))
                self.assertTrue(receipt.exists())
                self.assertIn("has a BLOCK review", self.status())
                if original is None:
                    path.unlink()
                else:
                    path.write_bytes(original)
        self.assert_reused()

    def test_hand_resolved_conflict_needs_review(self):
        self.start(**ALL_ON)
        self.hooks.reviewed_commit("shared.txt", "one\ntwo\n", "codex")
        self.git("switch", "-c", "other")
        self.hooks.reviewed_commit("shared.txt", "one\nother\n", "codex")
        self.git("switch", "main")
        self.hooks.reviewed_commit("shared.txt", "one\nmain\n", "codex")
        self.assertNotEqual(self.hooks.run_git("merge", "--no-ff", "--no-commit", "other").returncode, 0)
        for name, text in (("markers left", None), ("hand edit", "one\nmain and other\n")):
            with self.subTest(name=name):
                if text:
                    (self.fixture.repo / "shared.txt").write_text(text)
                self.git("add", "shared.txt")
                self.assert_blocked("Git cannot merge the two sides without conflicts")

    def test_octopus_merges_are_refused(self):
        self.start(**ALL_ON)
        for branch in ("one", "two"):
            self.git("switch", "-c", branch, "main")
            self.hooks.reviewed_commit(f"{branch}.txt", f"{branch}\n", "codex")
        self.git("switch", "main")
        self.git("merge", "--no-ff", "--no-commit", "one", "two")
        self.assertIn("octopus", self.status())
        self.git("merge", "--abort")
        self.git("merge", "--no-ff", "--no-verify", "-m", "Merge one and two", "one", "two")
        self.git("switch", "-c", "topic", "main~1")
        self.hooks.reviewed_commit("topic.txt", "topic\n", "codex")
        self.git("merge", "--no-ff", "--no-commit", "main")
        self.assert_blocked("is an octopus merge")


if __name__ == "__main__":
    unittest.main()
