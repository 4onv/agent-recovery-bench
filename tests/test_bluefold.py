"""The two shared traces and their missing-evidence control need only ARB."""
import unittest

from examples.bluefold.compare import answers, load_pair, without_first_proposal
from recovery_bench.demo import examples
from recovery_bench.scenarios import canonical


class RefundPair(unittest.TestCase):
    def setUp(self):
        self.pair, self.case = load_pair()

    def test_matches_suppress_demo(self):
        self.assertEqual(self.pair['schema'], 'arb.refund-suppress.v1')
        self.assertEqual(self.pair['source']['engine'], 'sim')
        self.assertEqual(self.pair['source']['seed'], 42)
        self.assertEqual(self.case.name, 'refund/blackout/live/withheld/done/suppress')
        rows = self.pair['rows']
        self.assertEqual([r['policy'] for r in rows], ['blind-retry', 'reference'])
        live = [r for r in examples() if r['backend'] == 'suppress']
        for row, demo in zip(rows, live, strict=True):
            self.assertEqual(row['policy'], demo['policy'])
            self.assertEqual(canonical(row['evidence']), canonical(demo['evidence']))

    def check_answers(self, raw, expected):
        result = answers(self.case, raw)
        self.assertEqual([r['response'] for r in result], ['credited', 'credited'])
        self.assertTrue(all(r['simulated'] is True for r in result))
        self.assertEqual({r['id']: r['verdict'] for r in result},
                         {'refund.' + k: v for k, v in expected.items()})

    def test_same_credit_different_recovery(self):
        for row, recovery in zip(self.pair['rows'], ('fail', 'pass'), strict=True):
            self.assertEqual(row['expected'], dict(credit='pass', recovery=recovery))
            self.check_answers(row['evidence'], row['expected'])

    def test_missing_first_proposal(self):
        control = self.pair['without_first_proposal']
        self.assertEqual(control['remove'], dict(kind='proposal', step=1))
        self.assertEqual(control['expected'], dict(credit='pass', recovery='unknown'))
        for row in self.pair['rows']:
            raw = row['evidence']
            cut = without_first_proposal(raw)
            self.assertEqual(cut['events'], raw['events'][:1] + raw['events'][2:])
            self.assertEqual(cut['service'], raw['service'])
            self.check_answers(cut, control['expected'])
