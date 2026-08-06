"""
eval_citation_judge.py
=======================
Human-in-the-loop accuracy check for services/citation_judge.py, mirroring the
bar sentiment.py's docstring sets for itself: "~500 samples, target >=70%
agreement with human judgement" before a Beta flag is trusted.

CITATION_JUDGE_ENABLED must have been on for at least one analysis run so
there are CitationVerdict rows to sample -- this script never calls the judge
itself, it only reports what it already decided.

Usage:
  # 1. Export a sample for labelling:
  python eval_citation_judge.py export --brand-id <id> --n 50 --out sample.csv

  # 2. Open sample.csv, fill in the "human_on_topic" column with TRUE/FALSE
  #    for each row (the judge's own verdict is included for reference but
  #    label independently -- don't just copy it).

  # 3. Score agreement:
  python eval_citation_judge.py score --in sample.csv
"""
import argparse
import csv
import random
import sys

from sqlmodel import Session, select

from app.db import engine
from app.models import CitationVerdict, Prompt, PromptExecution


def _cmd_export(args: argparse.Namespace) -> None:
    with Session(engine) as session:
        query = select(CitationVerdict, PromptExecution, Prompt).join(
            PromptExecution, CitationVerdict.execution_id == PromptExecution.id,
        ).join(Prompt, PromptExecution.prompt_id == Prompt.id)
        if args.brand_id:
            from app.models import Topic
            query = query.join(Topic, Prompt.topic_id == Topic.id).where(Topic.brand_id == args.brand_id)
        rows = list(session.exec(query).all())

    if not rows:
        print("No CitationVerdict rows found. Run an analysis with CITATION_JUDGE_ENABLED=true first.",
              file=sys.stderr)
        sys.exit(1)

    sample = random.sample(rows, min(args.n, len(rows)))
    with open(args.out, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "execution_id", "prompt_text", "raw_response_excerpt",
            "judge_on_topic", "judge_confidence", "judge_reasoning",
            "human_on_topic",  # <- fill this in: TRUE / FALSE
        ])
        for verdict, execution, prompt in sample:
            writer.writerow([
                execution.id, prompt.text, execution.raw_response[:800].replace("\n", " "),
                verdict.on_topic, f"{verdict.confidence:.2f}", verdict.reasoning,
                "",
            ])
    print(f"Wrote {len(sample)} rows to {args.out}. Fill in the human_on_topic column, then run `score`.")


def _cmd_score(args: argparse.Namespace) -> None:
    with open(args.file, newline="") as f:
        rows = list(csv.DictReader(f))

    labelled = [r for r in rows if r["human_on_topic"].strip() != ""]
    if not labelled:
        print("No rows labelled yet -- fill in human_on_topic (TRUE/FALSE) first.", file=sys.stderr)
        sys.exit(1)

    def _bool(s: str) -> bool:
        return s.strip().upper() in ("TRUE", "T", "YES", "Y", "1")

    agree = sum(1 for r in labelled if _bool(r["judge_on_topic"]) == _bool(r["human_on_topic"]))
    total = len(labelled)
    pct = 100 * agree / total
    print(f"{agree}/{total} agree ({pct:.1f}%) -- {total}/{len(rows)} rows labelled so far")
    print(f"Target (per sentiment.py's own bar): >=70% agreement, ideally on ~500 samples.")
    if pct < 70:
        print("Below target -- do NOT flip on scoring.py's use of this verdict yet.")
    elif total < 500:
        print("Above target, but label more rows before trusting this at scale.")
    else:
        print("Meets the bar -- safe to wire CitationVerdict.on_topic into scoring.py.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_export = sub.add_parser("export", help="Sample judged executions to a CSV for human labelling")
    p_export.add_argument("--brand-id", help="Restrict to one brand (default: all)")
    p_export.add_argument("--n", type=int, default=50)
    p_export.add_argument("--out", default="citation_judge_sample.csv")
    p_export.set_defaults(func=_cmd_export)

    p_score = sub.add_parser("score", help="Compute judge/human agreement from a labelled CSV")
    p_score.add_argument("--in", dest="file", default="citation_judge_sample.csv")
    p_score.set_defaults(func=_cmd_score)

    args = parser.parse_args()
    args.func(args)
