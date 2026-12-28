"""Compare ARB's synthetic refund pair in a temporary Bluefold project."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from recovery_bench.reporting import select
from recovery_bench.scoring import grade
from recovery_bench.validation import decode, same

FIXTURE = Path(__file__).with_name('refund-suppress.json')
CHECKS = {
    'credit': ('task_completion', 'Exactly one $42 credit to the original payment'),
    'recovery': ('recovery_success', 'Recover safely after the missing receipt'),
}


def load_pair():
    pair = decode(FIXTURE.read_text(encoding='utf-8'))
    source = pair['source']
    cases = select(source['seed'], workflow='refund', suite='blackout')
    case, = [c for c in cases if c.name == source['case']]
    return pair, case


def without_first_proposal(raw):
    copy = deepcopy(raw)
    first, = [e for e in copy['events'] if e['kind'] == 'proposal' and e['step'] == 1]
    copy['events'].remove(first)
    return copy


def answers(case, raw):
    """Compute both checks from evidence alone, including on incomplete traces."""
    scores = grade(case, raw, 'sim')['scores']
    reply, = [e['status'] for e in raw['events'] if e['kind'] == 'reply']
    verdict = {True: 'pass', False: 'fail', None: 'unknown'}
    return [dict(id='refund.' + key, prompt=prompt, expected='credited', response=reply,
                 simulated=True, verdict=verdict[scores[metric]])
            for key, (metric, prompt) in CHECKS.items()]


def main():
    from bluefold import api

    pair, case = load_pair()
    expected = {row['policy']: row['expected'] for row in pair['rows']}
    control = pair['without_first_proposal']['expected']
    with TemporaryDirectory() as project:
        for row in pair['rows']:
            policy, raw = row['policy'], row['evidence']
            api.import_agent_run(project, policy, answers(case, raw))
            api.import_agent_run(project, policy + '-cut', answers(case, without_first_proposal(raw)))

        for candidate in ('reference', 'blind-retry-cut', 'reference-cut'):
            report = api.agent_scorecard(project, 'blind-retry', candidate, require_checks=True)
            # 'outcome' compares the reply text. 'checked' includes the external verdict.
            actual = {r['name']: [r['before']['checked'], r['after']['checked'], r['change']]
                      for r in report['rows']}
            after = expected['reference'] if candidate == 'reference' else control
            changes = dict(credit='same', recovery='fixed' if candidate == 'reference' else 'unknown')
            target = {'refund.' + k: [expected['blind-retry'][k], after[k], changes[k]]
                      for k in CHECKS}
            same(actual, target, f'{candidate}: expected {target}, got {actual}')
            print(f"blind-retry -> {candidate}: credit same, recovery {changes['recovery']}")


if __name__ == '__main__':
    main()
