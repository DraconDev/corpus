"""Check the trial against raw acknowledgements and write a portable report."""
import json
import re
from pathlib import Path

from atlas_trial import ROOT, TRIAL
from corpus.packer import pack_directory


def verify(root):
    routes = {}
    for line in (root / "routing.md").read_text().splitlines()[2:]:
        account, lane, team, terms = line.split(" | ")
        routes[account] = lane, terms
        assert (root / f"{team}-handoff.md").is_file()
    checked = {}
    for line in (root / "00-review.md").read_text().splitlines()[3:]:
        account, date, sample = line.split(" | ")
        lane, terms = routes[account]
        deadline = (root / terms).read_text().splitlines()[2]
        limit, grace = map(int, re.findall(r"(\d+) seconds", deadline))
        ledger = f"ledger-{lane}-{date}.md"
        rows = (root / ledger).read_text().splitlines()[3:]
        row, = (r for r in rows if r.split(" | ")[0] == sample.split()[1])
        fields = row.split(" | ")
        actual = int(fields[5]) - int(fields[4])
        assert fields[1:3] == [lane, date] and actual == int(fields[3])
        checked[account] = (limit, grace, actual, ledger, terms, row)
    return checked


def report():
    full, overview = (json.loads((TRIAL / f"{kind}.json").read_text()) for kind in ("full", "overview"))
    pack = pack_directory(ROOT, "docs")
    assert full["source_fingerprint"] == overview["source_fingerprint"] == pack.fingerprint
    assert full["usage"]["model"] == overview["usage"]["model"]
    checked = verify(ROOT)
    output = [
        "# Atlas settlement audit", "",
        f"Scan {full['scan_id']} · {full['usage']['model']} · {len(pack.documents)} source files", "",
        "Four customers disputed delivery deadlines. Each claim names a date and a sample number. "
        "The routing table maps the customer to a lane. The signed terms set the permitted time, "
        "including grace. Each receipt records when the batch arrived and when it was acknowledged.", "",
        "## Two independent requests", "",
        "| Ledger detail | Provider input tokens | Findings |", "|---|---:|---:|",
    ]
    for label, data in [("Full receipts", full), ("Daily aggregates", overview)]:
        output.append(f"| {label} | {data['usage']['prompt_tokens']:,} | {len(data['findings'])} |")
    output.extend(["", "## Independent check", "",
                   "| Account | Deadline + grace | Elapsed | Over by | Full finding | Summary finding |",
                   "|---|---:|---:|---:|---|---|"])
    evidence = []
    for name, (limit, grace, actual, ledger, terms, row) in checked.items():
        delta = actual - limit - grace
        hits = []
        for data in (full, overview):
            matches = [f for f in data["findings"] if name.lower() in (f["id"] + f["summary"]).lower()]
            hits.append("Yes" if matches else "No")
        output.append(f"| {name} | {limit} + {grace} s | {actual} s | {delta:+} s | {hits[0]} | {hits[1]} |")
        evidence += [f"### {name}", "", f"`routing.md` → `{terms}` → `{ledger}`", "", f"    {row}", ""]
    output.extend(["", "## Interpretation", "",
        "The 100 Savant-written Atlas documents accompany 32 synthetic contracts, a review queue, "
        "a routing table and 256 deterministic daily ledgers with 32,768 receipts. Both prompts "
        "include the same review question and all non-ledger documents. The abbreviated run "
        "retains each ledger's title, volume, mean, maximum and owner. It lacks individual receipt times. "
        "A daily maximum cannot establish which sample exceeded its deadline.", "",
        "This tests evidence loss under one aggregation scheme. Targeted retrieval or a database query "
        "could also solve these four cases. The result does not establish that every shorter-context approach fails.", "",
        "## Receipt evidence", "", "Columns in order are sample, lane, day, elapsed seconds, receipt and "
        "confirmation seconds UTC, events, bytes, attempts, sink, worker and acknowledgement ID.", "",
        *evidence, f"Source fingerprint `{pack.fingerprint}`"])
    Path("ATLAS_REPORT.md").write_text("\n".join(output) + "\n")


if __name__ == "__main__":
    report()
