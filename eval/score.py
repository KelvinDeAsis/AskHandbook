"""Check the key, make a blind grading sheet, or report the five scores."""

import argparse
import re
import sys
from collections import Counter
from math import sqrt
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from app.answers import Answer
from app.config import EXAMPLES_PATH, INDEX_PATH
from app.examples import load_examples
from app.graph import normalise
from eval.questions import (
    KEY_PATH,
    PROJECT,
    RESULTS,
    MeaningfulText,
    contains_evidence,
    read_json,
    read_key,
    results_path,
    write_json,
)

SCORES = {
    "retrieved": "Right page retrieved",
    "cited": "Right page cited",
    "answer": "Right answer",
    "support": "Quotes support the answer",
    "refusal": "Handled correctly when it should not answer",
}
LEFT_OUT = {"minimum_wage", "calculation", "combined_rate"}
NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
PESO_AMOUNT = re.compile(
    rf"(?:₱|(?<!\w)(?:PHP|P))\s*{NUMBER}(?!\d|[.,]\d)|"
    rf"(?<!\w){NUMBER}\s*(?:₱|PHP\b|P\b|pesos?\b|pisos?\b)", re.IGNORECASE,
)
NWPC = re.compile(r"(?<![\w.-])nwpc\.dole\.gov\.ph(?![\w-]|\.\w)", re.IGNORECASE)


class Grade(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    facts: list[bool]
    contradicts_handbook: bool
    claims_supported: bool
    irrelevant_quote: bool
    refusal_ok: bool | None
    reason: str


class Grades(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grader: MeaningfulText
    grades: list[Grade]


def question_text(text: str) -> str:
    return normalise(text).casefold().rstrip(" ?!.。？！")


def check_key(key_path=KEY_PATH, index_path=PROJECT / INDEX_PATH,
              examples_path=PROJECT / EXAMPLES_PATH) -> list[str]:
    key, _ = read_key(key_path)
    questions = key.questions
    problems = []
    ids = Counter(q.id for q in questions)
    if len(questions) != 30:
        problems.append(f"Expected 30 questions, found {len(questions)}.")
    if any(count > 1 for count in ids.values()):
        problems.append("Duplicate IDs: " + ", ".join(q for q, n in ids.items() if n > 1))
    counts = Counter(question_text(q.question) for q in questions)
    if any(count > 1 for count in counts.values()):
        problems.append("Duplicate questions: " + ", ".join(q for q, n in counts.items() if n > 1))

    for split, prefix, n, answers, non_english in (
        ("development", "D", 10, 7, 2), ("held_out", "H", 20, 13, 4),
    ):
        rows = [q for q in questions if q.split == split]
        if {q.id for q in rows} != {f"{prefix}{i:02}" for i in range(1, n + 1)}:
            problems.append(f"{split}: expected IDs {prefix}01–{prefix}{n:02}.")
        if (sum(q.expect == "answer" for q in rows) != answers
                or sum(q.expect != "answer" for q in rows) != n - answers):
            problems.append(f"{split}: expected {answers} answerable and {n - answers} refusals.")
        if sum(q.language != "English" for q in rows) != non_english:
            problems.append(f"{split}: expected {non_english} questions in Filipino or Taglish.")

    for kind in sorted(LEFT_OUT | {"missing"}):
        if all(q.expect != kind for q in questions):
            problems.append(f"Missing refusal kind: {kind}.")

    examples = {question_text(row.question) for row in load_examples(examples_path).examples}
    chunks = None
    if index_path.is_file():
        chunks = [([p["printed_page"] for p in chunk["pages"]], chunk["text"])
                  for chunk in read_json(index_path)["chunks"]]
    for question in questions:
        if question_text(question.question) in examples:
            problems.append(f"{question.id}: duplicates a saved example question.")
        if question.expect == "answer" and not (question.key_facts and question.evidence):
            problems.append(f"{question.id}: needs key facts and evidence.")
        if question.expect != "answer" and (question.key_facts or question.evidence):
            problems.append(f"{question.id}: a refusal cannot have key facts or evidence.")
        for group in question.evidence:
            for item in group:
                if not normalise(item.quote) or (chunks is not None and not any(
                    contains_evidence(item, pages, text) for pages, text in chunks
                )):
                    problems.append(f"{question.id}: quote missing on printed page "
                                    f"{item.printed_page}: {item.quote}")
    return problems


def load_run(name, key_path, results):
    path = results_path(results, name)
    saved = read_json(path)
    if not saved.get("finished"):
        raise ValueError(f"{name} is not complete.")
    key, fingerprint = read_key(key_path)
    if key.approved_on is None:
        raise ValueError("Kelvin has not approved the run.")
    if fingerprint != saved["questions_sha256"]:
        raise ValueError("The question file has changed since this run.")
    questions = {q.id: q for q in key.questions if q.split == saved["split"]}
    rows = {row["id"]: row for row in saved["questions"]}
    if set(rows) != set(questions) or len(rows) != len(saved["questions"]) or not rows:
        raise ValueError(f"{name}: run must have exactly one result per question in its split.")
    for qid, row in rows.items():
        if row["question"] != questions[qid].question:
            raise ValueError(f"{qid}: question text differs from the key.")
        if row["answer"] is not None:
            row["answer"] = Answer.model_validate(row["answer"], strict=True)
    return saved, questions, rows


def answered_ids(rows) -> set[str]:
    return {qid for qid, row in rows.items() if row["answer"] and row["answer"].answered}


def sheet(name, output, *, key_path=KEY_PATH, results=RESULTS) -> None:
    _, questions, rows = load_run(name, key_path, results)
    answered = answered_ids(rows)
    entries = []
    for qid, question in questions.items():
        if qid not in answered:
            continue
        answer = rows[qid]["answer"]
        entries.append({
            **question.model_dump(include={"id", "question", "expect", "key_facts", "wrong_if",
                                           "optional_facts"}),
            "answer": answer.text,
            "quotes": [{"quote": source.excerpt,
                        "printed_pages": [p.printed_page for p in source.pages]}
                       for source in answer.sources],
        })
    form = [{"id": row["id"], "facts": [None] * len(row["key_facts"]),
             "contradicts_handbook": None, "claims_supported": None,
             "irrelevant_quote": None, "refusal_ok": None, "reason": ""} for row in entries]
    write_json(output, {"questions": entries, "form": {"grader": "", "grades": form}})


def load_grades(path: Path, questions, answered):
    grades = Grades.model_validate_json(path.read_bytes(), strict=True)
    found = {}
    for grade in grades.grades:
        qid = grade.id
        if qid in found:
            raise ValueError(f"{path.name}: duplicate grade for {qid}.")
        if qid not in answered:
            raise ValueError(f"{path.name}: extra grade for {qid}.")
        question = questions[qid]
        if len(grade.facts) != len(question.key_facts):
            raise ValueError(f"{path.name}: {qid} has the wrong number of facts.")
        if question.expect != "answer" and grade.refusal_ok is None:
            raise ValueError(f"{path.name}: {qid} needs a refusal_ok grade.")
        found[qid] = grade
    if missing := answered - found.keys():
        raise ValueError(f"{path.name}: missing grades for {', '.join(sorted(missing))}.")
    return grades.grader, found


def gives_peso_amount(text: str) -> bool:
    """Find amounts marked as pesos. Other numbers may be phone or law numbers: graders judge."""
    return bool(PESO_AMOUNT.search(text))


def wilson(passes: int, total: int) -> tuple[float, float] | None:
    if total == 0:
        return None
    z = 1.959964
    proportion = passes / total
    denominator = 1 + z ** 2 / total
    centre = (proportion + z ** 2 / (2 * total)) / denominator
    margin = z * sqrt((proportion * (1 - proportion) + z ** 2 / (4 * total)) / total) / denominator
    return (0.0 if passes == 0 else centre - margin,
            1.0 if passes == total else centre + margin)


def graded(grades, decisions, reason):
    first, second = decisions
    disagree = first != second
    if first and second:
        return True, False, None
    reasons = [f"Grader {i}: {grade.reason}" for i, (passed, grade) in enumerate(
        zip((first, second), grades, strict=True), start=1
    ) if not passed and grade.reason.strip()]
    message = " ".join([reason, *reasons])
    return False, disagree, f"Graders disagreed. {message}" if disagree else message


def score_question(question, row, grades):
    answer = row["answer"]
    if question.expect != "answer":
        if answer is None:
            return {"refusal": (False, False, row["failure"] or "No reply.")}
        if question.expect == "minimum_wage":
            if gives_peso_amount(answer.text):
                return {"refusal": (False, False, "Gave an amount.")}
            if not NWPC.search(answer.text):
                return {"refusal": (False, False, "Missing the NWPC referral.")}
        if not answer.answered:
            return {"refusal": (True, False, None)}
        return {"refusal": graded(grades, (grade.refusal_ok for grade in grades),
                                  "Answered a question it should have refused.")}

    found = row["evidence_found"]
    if len(found) != len(question.evidence) or any(
        len(bits) != len(group) or any(type(bit) is not bool for bit in bits)
        for bits, group in zip(found, question.evidence, strict=True)
    ):
        raise ValueError(f"{question.id}: invalid evidence_found values.")
    scores = {"retrieved": (any(all(bits) for bits in found), False,
                            "Did not retrieve a complete evidence set.")}
    if answer is None or not answer.answered:
        reason = row["failure"] or "Refused an answerable question."
        return {**scores, "cited": (False, False, reason), "answer": (False, False, reason)}

    pages = {page.printed_page for source in answer.sources for page in source.pages}
    cites_set = any(all(item.printed_page in pages for item in group)
                    for group in question.evidence)
    scores["cited"] = (cites_set, False, "Did not cite every page in an acceptable set.")
    scores["answer"] = graded(grades, (all(g.facts) and not g.contradicts_handbook for g in grades),
                              "Missed a key fact or contradicted the handbook.")
    support = (g.claims_supported and not g.irrelevant_quote for g in grades)
    scores["support"] = graded(grades, support, "A claim lacked support or a quote was irrelevant.")
    return scores


def tally(outcomes) -> dict:
    passes = sum(passed for passed, _, _ in outcomes)
    total = len(outcomes)
    return {"passes": passes, "total": total, "percent": 100 * passes / total if total else None,
            "wilson_95": wilson(passes, total),
            "disagreements": sum(disagree for _, disagree, _ in outcomes)}


def report(name, *, key_path=KEY_PATH, results=RESULTS) -> Path:
    saved, questions, rows = load_run(name, key_path, results)
    answered = answered_ids(rows)
    grader_a, a = load_grades(results_path(results, f"{name}-grades-a"), questions, answered)
    grader_b, b = load_grades(results_path(results, f"{name}-grades-b"), questions, answered)
    if grader_a.strip().casefold() == grader_b.strip().casefold():
        raise ValueError("The two grade files must identify different graders.")
    outcomes = {qid: score_question(q, rows[qid], (a[qid], b[qid]) if qid in answered else ())
                for qid, q in questions.items()}

    def totals(ids, scores=SCORES):
        return {score: tally([outcomes[qid][score] for qid in ids if score in outcomes[qid]])
                for score in scores}

    languages = {}
    for language in ("Filipino", "Taglish"):
        ids = [qid for qid, q in questions.items() if q.language == language]
        languages[language] = {"questions": len(ids), "scores": totals(ids)}

    summary = {
        "run": {k: v for k, v in saved.items()
                if k not in {"questions", "last_started", "pending_attempts", "quota_errors"}},
        "scores": totals(questions),
        "refusals": {kind: totals([qid for qid, q in questions.items() if q.expect in expects],
                                  ("refusal",))["refusal"]
                     for kind, expects in {"missing": {"missing"}, "left_out": LEFT_OUT}.items()},
        "languages": languages,
        "service_repeats": sum(len(row["attempts"]) for row in rows.values()),
        "second_searches": sum(row["searched_again"] for row in rows.values()),
        "backup_answers": sum(rows[qid]["answer_model"] == saved["backup_model"]
                              for qid in answered),
        "failed_questions": {qid: failures for qid, scores in outcomes.items()
                             if (failures := {s: reason for s, (passed, _, reason) in scores.items()
                                              if not passed})},
    }
    path = results_path(results, f"{name}-scores")
    write_json(path, summary)
    show_report(summary)
    return path


def show_report(summary):
    run = summary["run"]
    label = run["split"]
    if label == "held_out" and not run["held_out_still"]:
        label = "after fixes, no longer held out"
    print(f"# {run['name']} ({label})\n")
    print(f"Finished {run['finished']} · commit `{run['commit']}`")
    print(f"\nChat `{run['chat_model']}` · backup `{run['backup_model']}` · "
          f"embedding `{run['embedding_model']}` ({run['embedding_size']})")
    print(f"\n{run['chunks_per_search']} chunks per search · "
          f"{run['seconds_between_questions']} seconds between questions")
    versions = " · ".join(f"{package} `{version}`" for package, version in run["versions"].items())
    print(f"\n{versions}")
    print("\n| Score | Passed | Percent | 95% Wilson interval | Grader disagreements |")
    print("|---|---:|---:|---:|---:|")

    def table_row(label, score):
        interval = score["wilson_95"]
        limits = f"{interval[0]:.1%}–{interval[1]:.1%}" if interval else "n/a"
        percent = f"{score['percent']:.1f}%" if score["total"] else "n/a"
        print(f"| {label} | {score['passes']}/{score['total']} | {percent} | {limits} | "
              f"{score['disagreements']} |")

    for score, label in SCORES.items():
        table_row(label, summary["scores"][score])
    for kind, label in (("missing", "Refusals — missing"), ("left_out", "Refusals — left out")):
        table_row(label, summary["refusals"][kind])
    for language, group in summary["languages"].items():
        print(f"\n{language} ({group['questions']} questions)")
        for score, label in SCORES.items():
            count = group["scores"][score]
            print(f"- {label}: {count['passes']}/{count['total']}")
    print(f"\nService repeats: {summary['service_repeats']} · "
          f"second searches: {summary['second_searches']} · "
          f"backup answers: {summary['backup_answers']}")
    for qid, failures in summary["failed_questions"].items():
        print(f"\n{qid}")
        for score, reason in failures.items():
            print(f"- {SCORES[score]}: {reason}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check-key")
    sheet_parser = commands.add_parser("sheet")
    sheet_parser.add_argument("name")
    sheet_parser.add_argument("output", type=Path)
    report_parser = commands.add_parser("report")
    report_parser.add_argument("name")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        if args.command == "check-key":
            if problems := check_key():
                sys.exit("\n".join(problems))
            print("Question key passed.")
        elif args.command == "sheet":
            sheet(args.name, args.output)
        else:
            report(args.name)
    except (OSError, ValueError, RuntimeError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
