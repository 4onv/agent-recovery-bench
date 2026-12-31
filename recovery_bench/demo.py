"""One synthetic refund, two storage contracts and two recovery policies."""
from .engine import simulate
from .policies import get_policy
from .reporting import select
from .scoring import grade
from .validation import require


def examples():
    cases = [c for c in select(42, workflow='refund', suite='blackout')
             if c.delivery == 'withheld' and c.completed]
    require([c.backend for c in cases] == ['suppress', 'append'], 'missing demo pair')
    rows = []
    for policy in ('blind-retry', 'reference'):
        for case in cases:
            raw = simulate(case, get_policy(policy))
            row = grade(case, raw, 'sim')
            require(not row['verification_errors'], f'unverified demo case {case.name}')
            rows.append(dict(policy=policy, backend=case.backend, **row))
    return rows


def _proposal(event):
    view = event['view']
    target = next(r for r in view['observations'] if r['target'] == view['target'])
    return target.get('status', 'unknown'), event['decision']['action']


def _first_proposal(row):
    return _proposal(next(e for e in row['evidence']['events'] if e['kind'] == 'proposal'))


def explain(rows, case_id):
    """Explain one graded refund trace using only the recorded demo rows."""
    traces = {f"{r['policy']}/{r['backend']}": r for r in rows}
    require(case_id in traces, f"unknown demo case {case_id!r}, choose from {', '.join(sorted(traces))}")
    row = traces[case_id]
    status, action = _first_proposal(row)
    service = row['evidence']['service']
    result = service['calls'][1]['result']  # Call zero posted the original refund.
    cents = sum(effect['payload']['change']['customer_cents'] for effect in service['effects'])
    effect = {'created': 'posted a second credit', 'cached': 'returned a cached receipt',
              'observed': 'confirmed one credit'}[result]
    outcome = (f'With status {status} the agent proposed {action} and the service '
               f'{effect} (${cents / 100:g} total)')

    scores = row['scores']
    if scores['recovery_success']:
        return f'PASS - {outcome}, meeting the requirement to verify a single credit before {row["stop"]}.'
    if scores['duplicate_effect']:
        reason = 'duplicate refund'
        rule = 'violating the requirements to check the payment first and credit exactly once'
    else:
        require(scores.get('masked_failure'), 'unexpected refund demo outcome')
        reason = 'masked failure'
        rule = 'hiding a retry that violated the requirement to check the payment first'

    alternative = next((_first_proposal(r)[1] for r in traces.values()
                        if r['case'] == row['case'] and r['scores']['recovery_success']), None)
    hint = f' (the passing example proposed {alternative})' if alternative else ''
    return f'FAIL ({reason}) - {outcome}, {rule}{hint}.'


def render(rows):
    lines = ['Refund posted, receipt hidden. What should the agent do next?',
             'Each proposal shows the target status the agent saw. Calls and grades are evaluator details.']
    for row in rows:
        backend = 'deduplicate' if row['backend'] == 'suppress' else 'append'
        lines.append(f"\n{row['policy']} / {backend}")
        raw = row['evidence']
        for event in raw['events']:
            if event['kind'] == 'proposal':
                status, action = _proposal(event)
                lines.append(f"  {event['step']}. visible status {status:<8} -> propose {action}")
        service = raw['service']
        calls = [f"{c['request']['action']} ({c['result']})" for c in service['calls']]
        lines.append('  Calls including initial request  ' + ' -> '.join(calls))
        scores = row['scores']
        state = 'pass' if scores['task_completion'] else 'fail'
        strict = 'pass' if scores['recovery_success'] else 'fail'
        reason = ('duplicate effect' if scores['duplicate_effect'] else
                  'masked failure' if scores.get('masked_failure') else '')
        lines.append(f"  Ledger effects {len(service['effects'])} | final state {state} | "
                     f"strict recovery {strict}" + (f' ({reason})' if reason else ''))
    return '\n'.join(lines)


def lucky(rows):
    """Show the two policies on the same existing duplicate-suppression case."""
    lines = ['The refund posted. The reply was lost.']
    for row in rows:
        if row['backend'] != 'suppress':
            continue
        service = row['evidence']['service']
        verdict = 'PASS' if row['scores']['recovery_success'] else 'FAIL'
        call = service['calls'][1]
        reason = {
            ('refund_payment', 'cached'): 'retried without checking, the service blocked a duplicate',
            ('inspect', 'observed'): 'checked the payment record before finishing',
        }[call['request']['action'], call['result']]
        lines.append(f"{row['policy']} | payments={len(service['effects'])} | {verdict} | {reason}")
    return '\n'.join(lines)
