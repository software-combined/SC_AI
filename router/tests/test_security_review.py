"""Required specialist reviews reach both clients through the release bundle."""
import json
from pathlib import Path
import unittest

from tests.loading import load

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT.parent / 'plugins/development/scg-review'
setup = load(PLUGIN / 'scripts/setup.py', 'security_review_setup')


class SecurityReviewTests(unittest.TestCase):
    def test_setup_rejects_missing_lanes_before_running_scanner(self):
        expected = ['correctness', 'quality', 'adversarial', 'security', 'cicd']
        self.assertEqual(setup.LANES, expected)
        for missing in expected:
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, missing):
                setup.verify_config({'required_lanes': [lane for lane in expected if lane != missing]})

    def test_cicd_agent_and_parent_use_the_installed_optimisation_skill(self):
        agent = (PLUGIN / 'agents/review-cicd.md').read_text(encoding='utf-8')
        parent = (PLUGIN / 'skills/pre-commit-review/SKILL.md').read_text(encoding='utf-8')
        self.assertNotRegex(agent.split('---')[1], r'(?m)^(model|effort):')
        self.assertIn('scg-review:review-cicd', parent)
        for text in (agent, parent):
            self.assertIn('scg-optimise-ci:optimise-ci', text)
        approval = parent.split('## Step 10:', 1)[1]
        for lane in setup.LANES:
            self.assertIn(f'--pass {lane}=', approval)

    def test_both_clients_ship_the_same_model_agnostic_security_contract(self):
        skill = PLUGIN / 'skills/security-review/SKILL.md'
        self.assertTrue(skill.is_file())
        agent = (PLUGIN / 'agents/review-security.md').read_text(encoding='utf-8')
        frontmatter = agent.split('---')[1]
        self.assertNotIn('model:', frontmatter)
        self.assertNotIn('effort:', frontmatter)
        self.assertIn('security-review', agent)
        codex = json.loads((PLUGIN / '.codex-plugin/plugin.json').read_text(encoding='utf-8'))
        self.assertEqual(codex['skills'], './skills/')
        claude = json.loads((PLUGIN / '.claude-plugin/plugin.json').read_text(encoding='utf-8'))
        self.assertEqual(claude['version'], codex['version'])

    def test_security_assignments_check_documented_controls_in_both_clients(self):
        parent = (PLUGIN / 'skills/pre-commit-review/SKILL.md').read_text(encoding='utf-8')
        skill = (PLUGIN / 'skills/security-review/SKILL.md').read_text(encoding='utf-8')
        self.assertIn('role check', parent)
        self.assertIn('role `check`', skill)
        self.assertIn('role `verify`', skill)
        self.assertIn('no applicable control', skill)
        self.assertIn('needs_validation', skill)
        self.assertIn('❌ Block', skill)
        for path in ('skills/pre-commit-review/SKILL.md', 'references/lanes.md',
                     'skills/security-review/SKILL.md', 'skills/security-review/agents/openai.yaml',
                     'agents/review-security.md'):
            with self.subTest(path=path):
                prompt = (PLUGIN / path).read_text(encoding='utf-8').lower()
                self.assertIn('documented controls', prompt)
                self.assertNotRegex(prompt, r'discover|attacker|reachable security flaws')

    def test_coverage_alone_is_separate_from_required_control_evidence(self):
        for path in ('references/lanes.md', 'skills/security-review/SKILL.md',
                     'references/reviews.md', 'agents/review-security.md'):
            with self.subTest(path=path):
                text = ' '.join((PLUGIN / path).read_text(encoding='utf-8').split())
                self.assertNotIn('incomplete coverage (`❌ Block`)', text)
                self.assertNotIn('Incomplete required coverage, unresolved material evidence', text)
                self.assertNotIn('full staged-file coverage', text)
                self.assertRegex(text.lower(), r'coverage(?: gap)? alone never blocks')

    def test_release_bundle_includes_specialist_agents_skills_and_licence(self):
        release = load(ROOT / 'packaging/release.py', 'security_review_release')
        files = release.plugin_files(ROOT)
        self.assertIn('plugins/development/scg-optimise-ci/skills/optimise-ci/SKILL.md', files)
        for name in ('agents/review-cicd.md', 'agents/review-security.md', 'skills/security-review/SKILL.md',
                     'support/cloudflare-LICENSE.txt'):
            self.assertIn('plugins/development/scg-review/' + name, files)


if __name__ == '__main__':
    unittest.main()
