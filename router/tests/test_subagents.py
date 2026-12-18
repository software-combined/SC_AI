import json
from pathlib import Path
import unittest

from tests.loading import load

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT.parent / 'plugins/agents/scg-subagents'
SKILL = PLUGIN / 'skills/optimal-subagents'


def module(name, path):
    return load(path, name)


pareto = module('pareto', SKILL / 'scripts/pareto.py')


class SubagentsTest(unittest.TestCase):
    def test_frontier_keeps_tradeoffs_and_ties_but_removes_dominated(self):
        rows = [{'model': name, 'cost_usd': cost, 'score': score} for name, cost, score in
                [('cheap', 1, 10), ('better', 2, 20), ('dominated', 3, 15),
                 ('tie', 2, 20), ('ceiling', 5, 25), ('same-cost-worse', 2, 10)]]
        self.assertEqual([r['model'] for r in pareto.frontier(rows)],
                         ['cheap', 'better', 'tie', 'ceiling'])

    def test_missing_and_proxy_scores_do_not_enter_aa_frontier(self):
        data = json.loads((SKILL / 'references/model-evidence.json').read_text(encoding='utf-8'))
        rows, excluded = pareto.candidates(data, 'intelligence', 'aa_task', 20000, 5000)
        self.assertFalse(any('contributor' in r['model'] or 'qwen' in r['model'] for r in rows))
        self.assertTrue(any('contributor' in r for r in excluded))
        self.assertFalse(any('muse' in r['model'] and 'xhigh' in r['model'] for r in rows))
        rows, excluded = pareto.candidates(data, 'webdev', 'scenario', 20000, 5000)
        self.assertFalse(any('qwen/qwen3.8-max-0902' in r['model'] for r in rows))
        self.assertTrue(any('qwen' in r and 'effort' in r for r in excluded))
        self.assertFalse(any(r['model'].startswith('gpt-5.5') for r in rows))
        with self.assertRaises(ValueError):
            pareto.candidates(data, 'webdev', 'aa_task', 20000, 5000)
        with self.assertRaises(ValueError):
            pareto.candidates(data, 'terminal', 'scenario', -1, 5000)

    def test_diagnosis_evidence_never_inherits_a_general_or_retired_score(self):
        data = json.loads((SKILL / 'references/model-evidence.json').read_text(encoding='utf-8'))
        self.assertIn('itbench', pareto.METRICS)
        rows, _ = pareto.candidates(data, 'itbench', 'scenario', 20000, 5000)
        scores = {r['model']: r['score'] for r in rows}
        self.assertAlmostEqual(scores['anthropic/claude-opus-5.5 / max'], 0.382, places=3)
        self.assertNotIn('openai/gpt-6-astra / max', scores)
        for pair in ('openai/gpt-6.3-astra / max', 'anthropic/claude-fable-5.2 / max'):
            self.assertNotIn(pair, scores)
        with self.assertRaises(ValueError):
            pareto.candidates(data, 'itbench', 'aa_task', 1, 1)

    def test_policy_routes_only_use_measured_pairs_and_keep_diagnosis_separate(self):
        data = json.loads((SKILL / 'references/model-evidence.json').read_text(encoding='utf-8'))
        pairs = {(row['aa_identity'].split(' (')[0], row['effort'])
                 for row in data['models'] if row['aa_eligible']}
        refs = SKILL / 'references'
        diagnosis = (refs / 'diagnosis.md').read_text(encoding='utf-8')
        self.assertIn('references/diagnosis.md', (SKILL / 'SKILL.md').read_text(encoding='utf-8'))
        for name in ['fallbacks.md', 'planning.md', 'roster.md', 'cybersecurity.md']:
            self.assertIn('(diagnosis.md)', (refs / name).read_text(encoding='utf-8'))
        for document in (diagnosis, (refs / 'fallbacks.md').read_text(encoding='utf-8')):
            checked = 0
            for line in document.splitlines():
                if not line.startswith('| ') or '`' not in line:
                    continue
                for cell in line.split('|')[2:4]:
                    for pair in cell.split(' → '):
                        if '`' in pair:
                            name, effort, _ = pair.strip().split('`')
                            self.assertIn((name.strip(), effort), pairs)
                            checked += 1
            self.assertGreaterEqual(checked, 4)
        for rule in ('fresh context', 'read-only', 'pause implementation', 'emergency containment'):
            self.assertIn(rule, ' '.join(diagnosis.split()))

    def test_scenario_uses_route_price_and_preserves_real_zero_score(self):
        row = {'id': 'test', 'effort': 'max', 'aa_eligible': True,
               'scores': {'terminal': 0}, 'prices_usd_per_million': {'input': 2, 'output': 10}}
        rows, excluded = pareto.candidates({'models': [row], 'prescribed_efforts': {'test': 'max'}},
                                          'terminal', 'scenario', 20000, 5000)
        self.assertAlmostEqual(rows[0]['cost_usd'], 0.09)
        self.assertEqual(rows[0]['score'], 0)
        self.assertEqual(excluded, [])

    def test_role_efforts_keep_their_own_scores_and_costs(self):
        rows = [{'id': 'worker', 'effort': effort, 'aa_eligible': True,
                 'scores': {'intelligence': score}, 'aa_task_usd': cost}
                for effort, score, cost in [('high', 42, .26), ('max', 51, .96),
                                            ('unknown', 99, .01)]]
        data = {'models': rows, 'prescribed_efforts': {'worker': 'max'},
                'eligible_efforts': {'worker': ['high', 'max']}}
        included, excluded = pareto.candidates(data, 'intelligence', 'aa_task', 0, 0)
        self.assertEqual([(row['model'], row['score'], row['cost_usd']) for row in included],
                         [('worker / high', 42, .26), ('worker / max', 51, .96)])
        self.assertEqual(len(excluded), 1)
        del data['eligible_efforts']
        included, _ = pareto.candidates(data, 'intelligence', 'aa_task', 0, 0)
        self.assertEqual([row['model'] for row in included], ['worker / max'])

    def test_every_model_has_one_prescribed_effort_in_evidence_and_catalogue(self):
        data = json.loads((SKILL / 'references/model-evidence.json').read_text(encoding='utf-8'))
        self.assertEqual(set(data['prescribed_efforts']), {r['id'] for r in data['models']})
        catalogue = (SKILL / 'references/catalogue.md').read_text(encoding='utf-8')
        for model, effort in data['prescribed_efforts'].items():
            self.assertEqual(catalogue.count(f'| `{model}` | `{effort}` |'), 1)
        self.assertEqual(data['prescribed_efforts']['meta/muse-spark-1.3'], 'max')
        self.assertEqual(data['prescribed_efforts']['meta/muse-spark-1.3-contributor'], 'xhigh')

if __name__ == '__main__':
    unittest.main()
