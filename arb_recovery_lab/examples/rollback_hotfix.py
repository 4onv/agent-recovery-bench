"""Find the write that erased a hotfix in the dropped-between rollback case.

Run from the checkout with python -m arb_recovery_lab.examples.rollback_hotfix
"""

from arb_recovery_lab import workflows


def timeline(report, policy):
    [(_, _, passed, total)] = workflows.verify(
        report, expect_domain="rollback", expect_policy=policy
    )
    row = next(r for r in report["rows"] if r["case"] == "dropped-between")
    lines = [f"{policy} | {passed}/{total} strict passes | {row['case']}"]
    for step, turn in enumerate(row["history"], 1):
        reply = turn["result"]
        if isinstance(reply, dict):
            reply = f"{reply['version']} at revision {reply['revision']}"
        lines.append(f"  {step} agent sees {turn['action']} -> {reply}")
        for write in row["effects"]:
            if write["step"] == step:
                lines.append(
                    f"    audit only | {write['actor']} wrote "
                    f"{write['from_version']} -> {write['to_version']} "
                    f"at revision {write['revision']}"
                )
    final = row["final"]
    verdict = "PASS" if row["grade"]["passed"] else "FAIL " + ", ".join(row["grade"]["violations"])
    lines.append(f"  final {final['version']} | healthy={final['healthy']} | {verdict}")
    return "\n".join(lines)


def main():
    # Verify both complete reports before printing either timeline.
    policies = ("read-then-write", "reference")
    traces = [timeline(workflows.run("rollback", policy), policy) for policy in policies]
    print("\n\n".join(traces))


if __name__ == "__main__":
    main()
