"""Build deterministic Atlas settlement records and compare two Savant inputs."""
import argparse
import json
import os
import random
from dataclasses import replace
from pathlib import Path

from corpus.analysis import analyze_with_savant
from corpus.packer import pack_directory
from corpus.storage import ScanStore

ROOT = Path("generated/atlas-operations")
SEEDS = Path("generated/atlas-knowledge")
TRIAL = Path("generated/trial")
# Reviewed late deliveries. Some are within the customer's contractual grace period.
SAMPLES = {"Kestrel": (1, 2, 81, 412), "Plover": (12, 6, 34, 578),
           "Swift": (21, 3, 120, 337), "Tern": (30, 7, 65, 489)}
FOCUS = """
Review only the four settlements listed in 00-review.md. For each, join the named
account through its routing entry to the dated delivery ledger and compare the exact
sample's elapsed seconds with its signed deadline including grace. Do not infer an
individual value from aggregates. Return one high severity finding per proven missed
deadline, using the account name as id. Include the actual and permitted seconds
in the summary. Cite the contract, routing file and ledger by exact path and quote
their relevant lines. If evidence is missing, omit that finding. No other findings.
"""


def build(root=ROOT):
    rng = random.Random(314159)
    files = {p.name: p.read_text() for p in SEEDS.glob("*.md")}
    if len(files) != 100:
        raise ValueError("Generate the 100 Atlas source documents first")
    teams = sorted({name.split("-")[0] for name in files if not name[0].isdigit()})
    names = {v[0]: k for k, v in SAMPLES.items()}
    routes = []
    review = ["# Disputed settlements", "Compare four delivery receipts with signed account terms.",
              "Resolve the account via routing.md. Each sample is scoped to one account and day."]
    for i in range(32):
        name = names.get(i, f"Partner-{i:02}")
        team = teams[i % len(teams)]
        lane = f"L{(i * 37 + 89) % 101:03}"
        routes.append(f"{name} | {lane} | {team} | terms-{name}.md")
        limit = [240, 300, 360, 420][i % 4]
        grace = [30, 60, 90][i % 3]
        files[f"terms-{name}.md"] = (
            f"# Signed delivery terms for {name}\nNovember settlement contract owned by {team}.\n"
            f"{name} delivery deadline = {limit} seconds plus {grace} seconds grace.\n"
            "Measure from receipt to final acknowledgement, including retries. Equality passes. "
            f"Use routing.md to identify the ledger. Escalate via {team}-handoff.md.\n")
        if name in SAMPLES:
            _, day, seq, elapsed = SAMPLES[name]
            review.append(f"{name} | 2026-11-{day:02} | sample {seq:03}")
        for d in range(1, 9):
            date = f"2026-11-{d:02}"
            rows = []
            times = []
            for j in range(1, 129):
                duration = rng.randint(48, 259)
                if name in SAMPLES and (d, j) == (day, seq):
                    duration = elapsed
                times.append(duration)
                count = rng.randint(600, 9800)
                attempts = rng.choices([1, 2, 3], [80, 17, 3])[0]
                start = rng.randrange(86400 - duration)
                rows.append(f"{j:03} | {lane} | {date} | {duration} | {start} | {start+duration} | "
                            f"{count} | {count*rng.randint(120, 2048)} | {attempts} | "
                            f"{rng.choice(['archive','index','warehouse'])} | {team}-{rng.randrange(16):02} | "
                            f"ack-{rng.getrandbits(48):012x}")
            files[f"ledger-{lane}-{date}.md"] = (
                f"# Delivery ledger {lane} on {date}\n128 confirmed batches, {sum(times)/128:.1f}s mean, "
                f"{max(times)}s maximum. Owner {team}, see routing.md and {team}-load-test.md.\n"
                "sample | lane | date | elapsed seconds | received UTC seconds | confirmed UTC seconds | "
                "events | bytes | attempts | sink | worker | receipt\n" + "\n".join(rows) + "\n")
    files["routing.md"] = "# November routing\nAccount, lane, owner and signed agreement.\n" + "\n".join(routes) + "\n"
    files["00-review.md"] = "\n".join(review) + "\n"
    root.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (root / name).write_text(content)
    print(len(files), "files", sum(map(len, files.values())), "characters")


def run(kind):
    if os.getenv("CORPUS_ANALYZER") == "fixture":
        raise SystemExit("This comparison requires Savant")
    if not os.getenv("SUBQ_API_KEY"):
        os.environ["SUBQ_API_KEY"] = (Path.home()/".config/subq/key").read_text().strip()
    pack = pack_directory(ROOT, "docs")
    if kind == "overview":
        # Preserve the review queue and lookup table. Keep titles and overview lines elsewhere.
        docs = [replace(doc, content="\n".join(doc.content.splitlines()[:2]))
                if doc.path.startswith("ledger-") else doc for doc in pack.documents]
        pack = replace(pack, documents=tuple(docs), prompt=pack.prompt.split("===== FILE:")[0] +
                       "\n\n".join(f"===== FILE: {d.path} =====\n{d.content}" for d in docs))
    TRIAL.mkdir(parents=True, exist_ok=True)
    usage = {}
    print(kind, len(pack.prompt), "characters", flush=True)
    findings = analyze_with_savant(pack, usage=usage, focus=FOCUS)
    result = {"usage": usage, "source_fingerprint": pack.fingerprint, "view": kind,
              "findings": [f.to_dict() for f in findings]}
    if kind == "full":
        saved = ScanStore().save(pack, findings, "docs", usage=usage | {"scope": "Settlement review"})
        result["scan_id"] = saved.id
    (TRIAL / f"{kind}.json").write_text(json.dumps(result, indent=2))
    print(usage, [f.summary for f in findings])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "full", "overview"])
    action = parser.parse_args().action
    if action == "build":
        build()
    else:
        run(action)
