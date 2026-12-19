import json
from pathlib import Path

V = Path(__file__).resolve().parent


def main():
    plan = json.loads((V / "expected.json").read_text())
    helpers = set(plan["helper_entrypoints"])
    execs = [json.loads(l) for l in (V / "executions.jsonl").read_text().splitlines() if l.strip()]
    sels = [json.loads(l) for l in (V / "selection.jsonl").read_text().splitlines() if l.strip()]
    bins = [l.split("\t") for l in (V / "binaries.tsv").read_text().splitlines() if l.strip()]

    assert not (V / "STOP.txt").exists(), "STOP.txt present"
    assert all(e["exit"] == 0 for e in execs), "non-zero command exit"
    assert all(s["matched"] and not s["skipped_or_empty"] for s in sels), "selection mismatch or skip"

    all_top = set()
    all_sub = set()
    helper_hits = set()
    for s in sels:
        for t in s["passes"]:
            if "/" in t:
                all_sub.add(t)
            elif t in helpers:
                helper_hits.add(t)
            else:
                all_top.add(t)

    lines = [
        f"commands_total={len(execs)}",
        f"commands_exit_0={sum(1 for e in execs if e['exit'] == 0)}",
        f"test_invocations={len(sels)}",
        f"test_invocations_matched={sum(1 for s in sels if s['matched'] and not s['skipped_or_empty'])}",
        f"binaries_built={len(bins)}",
        f"distinct_behavioral_top_tests={len(all_top)}",
        f"distinct_behavioral_subtests={len(all_sub)}",
        f"distinct_inert_helper_entrypoints={len(helper_hits)} (0 behavioral credit)",
        "reconcile_status=PASS",
    ]
    (V / "reconciliation.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
