"""Domain folders preserve plugin discovery, package boundaries and delivery."""
import json
from pathlib import Path
import re
import tempfile
import unittest

from tests.test_agent_skills import release, skills

ROOT = Path(__file__).resolve().parents[1]


class PluginLayoutTests(unittest.TestCase):
    def delivered_evals(self, name, skill):
        catalog = ROOT.parent / '.agents/plugins/marketplace.json'
        entries = json.loads(catalog.read_text())['plugins']
        paths = [entry['source']['path'] for entry in entries if entry['name'] == name]
        self.assertEqual(paths, [f'./plugins/development/{name}'])
        source = ROOT.parent / paths[0]
        target = self.root / 'marketplace'
        skills.write_marketplace(target, ROOT.parent / 'plugins')
        plugin = target / 'plugins' / name
        entry = plugin / 'skills' / skill / 'SKILL.md'
        self.assertEqual(list(plugin.rglob('SKILL.md')), [entry])
        bundled = set(release.plugin_files(ROOT))
        cases = entry.parent / 'evals/evals.json'
        for page in [*plugin.rglob('*.md'), cases]:
            original = source / page.relative_to(plugin)
            self.assertIn(original.relative_to(ROOT.parent).as_posix(), bundled)
            self.assertEqual(page.read_bytes(), original.read_bytes())
            if page == cases:
                continue
            for link in re.findall(r'\]\(([^)]+)\)', page.read_text(encoding='utf-8')):
                path = link.split('#')[0]
                if path and '://' not in path:
                    resolved = (page.parent / path).resolve()
                    self.assertTrue(resolved.is_relative_to(plugin.resolve()) and resolved.is_file(), link)

        scenarios = json.loads(cases.read_text(encoding='utf-8'))['evals']
        by_id = {case['id']: case for case in scenarios}
        self.assertEqual(len(by_id), len(scenarios))
        return by_id

    def test_optimise_ci_delivers_linked_guides_and_gradable_cases(self):
        cases = self.delivered_evals('scg-optimise-ci', 'optimise-ci')
        self.assertEqual(len({case['prompt'].strip() for case in cases.values()}), len(cases))
        self.assertTrue(set(range(1, 34)).issubset(cases))
        for case_id, case in cases.items():
            with self.subTest(case_id=case_id):
                self.assertIsInstance(case['expectations'], list)
                self.assertTrue(case['prompt'].strip())
                self.assertTrue(case['expected_output'].strip())
                self.assertGreaterEqual(len({item.strip() for item in case['expectations'] if item.strip()}), 2)

    def test_n8n_marketplace_delivers_one_entry_and_all_linked_guides(self):
        by_id = self.delivered_evals('scg-n8n', 'n8n-modular-builder')
        # Preserve the original 73 checks and at least two per supplementary case.
        original = (6, 7, 10, 8, 7, 6, 6, 6, 6, 6, 5)
        for case_id in range(1, 25):
            with self.subTest(case_id=case_id):
                minimum = original[case_id - 1] if case_id <= len(original) else 2
                checks = by_id[case_id]['expectations']
                self.assertIsInstance(checks, list)
                self.assertGreaterEqual(len({check.strip() for check in checks if check.strip()}), minimum)

    def test_factory_migration_delivers_one_independent_skill_to_both_clients(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / 'marketplace'
            relative = 'skills/ai-agent-factory-method/SKILL.md'
            old = target / 'plugins/scg-subagents' / relative
            old.parent.mkdir(parents=True)
            old.write_text('previous bundled factory skill')
            (target / skills.MARKER).write_text('router-owned fixture')
            names = skills.write_marketplace(target, ROOT.parent / 'plugins')
            self.assertIn('scg-agent-factory', names)
            self.assertIn('scg-subagents', names)
            delivered = target / 'plugins/scg-agent-factory' / relative
            source = ROOT.parent / 'plugins/agents/scg-agent-factory' / relative
            self.assertEqual(delivered.read_bytes(), source.read_bytes())
            self.assertEqual(list((target / 'plugins').glob('*/' + relative)),
                             [delivered])
            bundled = set(release.plugin_files(ROOT))
            self.assertIn(source.relative_to(ROOT.parent).as_posix(), bundled)
            self.assertNotIn('plugins/agents/scg-subagents/' + relative, bundled)
            for manifest in ('.agents/plugins/marketplace.json',
                             '.claude-plugin/marketplace.json'):
                entries = json.loads((target / manifest).read_text())['plugins']
                self.assertEqual([p['name'] for p in entries].count('scg-agent-factory'), 1)
                entry = next(p for p in entries if p['name'] == 'scg-agent-factory')
                path = entry['source']
                if isinstance(path, dict):
                    path = path['path']
                self.assertEqual((target / path / relative).read_bytes(), source.read_bytes())

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.plugins = self.root / 'plugins'
        self.source = self.plugins / 'development/scg-example'
        for client in ('codex', 'claude'):
            self.write(f'.{client}-plugin/plugin.json',
                       json.dumps({'name': 'scg-example', 'version': '0.1.0'}))
        self.write('skills/example/SKILL.md', '# Example\n')
        self.write('scripts/setup.py', '# retained helper\n')
        self.write('scripts/measure.py', '# retained skill helper\n')
        self.write('scripts/updater.py', '# retired updater\n')
        self.write('scripts/scheduling.py', '# retired scheduler\n')

    def write(self, relative, text):
        path = self.source / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def test_grouped_sources_keep_flat_client_paths_and_identical_skill_bytes(self):
        target = self.root / 'marketplace'
        self.assertEqual(sorted(skills.plugin_sources(self.plugins)), ['scg-example'])
        self.assertEqual(skills.write_marketplace(target, self.plugins), ['scg-example'])
        for manifest, field in (('.agents/plugins/marketplace.json', 'codex'),
                                ('.claude-plugin/marketplace.json', 'claude')):
            entry = json.loads((target / manifest).read_text())['plugins'][0]
            path = entry['source']['path'] if field == 'codex' else entry['source']
            self.assertEqual(path, './plugins/scg-example')
            self.assertEqual((target / path / 'skills/example/SKILL.md').read_bytes(),
                             (self.source / 'skills/example/SKILL.md').read_bytes())

    def test_grouped_bundle_keeps_helpers_and_withholds_retired_updaters(self):
        prefix = 'plugins/development/scg-example/'
        self.assertEqual(set(release.plugin_files(self.root)), {
            prefix + '.codex-plugin/plugin.json', prefix + '.claude-plugin/plugin.json',
            prefix + 'skills/example/SKILL.md', prefix + 'scripts/setup.py', prefix + 'scripts/measure.py',
        })

    def test_duplicate_names_are_refused_before_a_marketplace_is_written(self):
        duplicate = self.plugins / 'finance/scg-example/.codex-plugin'
        duplicate.mkdir(parents=True)
        (duplicate / 'plugin.json').write_text('{}')
        target = self.root / 'marketplace'
        with self.assertRaisesRegex(ValueError, 'duplicate plugin name'):
            skills.write_marketplace(target, self.plugins)
        self.assertFalse(target.exists())

    def test_domain_navigation_covers_every_skill_and_ships_with_the_bundle(self):
        bundled = set(release.bundle_files(ROOT))
        pages = [ROOT.parent / 'plugins/README.md', *sorted((ROOT.parent / 'plugins').glob('*/README.md'))]
        linked = set()
        for page in pages:
            self.assertIn(page.relative_to(ROOT.parent).as_posix(), bundled)
            for target in re.findall(r'\]\(([^)]+)\)', page.read_text()):
                relative = target.split('#')[0]
                if not relative or '://' in relative:
                    continue
                path = (page.parent / relative).resolve()
                self.assertTrue(path.is_file(), (page, target))
                linked.add(path)
                if not relative.endswith('.json'):
                    self.assertIn(path.relative_to(ROOT.parent).as_posix(), bundled)
        self.assertTrue(set((ROOT.parent / 'plugins').rglob('SKILL.md')) <= linked)


if __name__ == '__main__':
    unittest.main()
