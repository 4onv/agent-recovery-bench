# Review a refund after a lost reply

**Proposed scorecard layout.** This is a worked example using the synthetic
lucky refund demo. It adds no benchmark scores or output fields.

From the checkout root, run the demo offline.

```sh
python -m recovery_bench demo --lucky
```

The refund posted, but the reply never arrived. Both policies finish with
one payment. The ledger answers “Did the customer get the refund?” The
decision trace answers “Was the next action justified?”

## Read the same plan three ways

Require one simulator case, `refund/blackout/live/withheld/done/suppress`.
Count **observed** only when that required episode is present and verified.
Count **payments** as ledger effects for that episode. A cached reply adds
no payment.

| Report | Required | Observed | Payments | Gate decision and reason | Operator next step |
|---|---:|---:|---:|---|---|
| Blind retry | 1 | 1 | 1 | `fail` (1). The service suppressed a second payment, masking an unchecked retry. | Block release. Fix the retry decision and rerun the case. |
| Reference | 1 | 1 | 1 | `pass` (0). The agent inspected the record, saw the credit and finished. | Continue to the next release check. |
| Report from the combined suite only | 1 | 0 | Unknown | `invalid` (2). The required blackout case is missing. | Block release. Collect the missing episode and check the original plan again. |

For the first row, `task_completion` is true and `recovery_success` is false.
In the last row, zero observed cases tells us nothing about how many payments
occurred. `pass^k` is unavailable for these scripted examples. **Cost** is
unknown because the demo does not measure it.

The demo prints the two policies. The third row illustrates a separate
[gate check](VERDICT_CONTRACT.md#exit-status-and-verdict). See the
[Lab example](GATE_LAB.md#catch-a-failure-with-one-payment) for another
way one payment can hide a failed recovery.
