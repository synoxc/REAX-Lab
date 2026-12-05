"""Deterministic claim scoring and protocol-matched comparisons."""
from .benchmark import TASKS, digest, packet
from .evidence import records

SCORER = "exact-evidence-v1"


def evaluate(submission):
    if not isinstance(submission, dict) or set(submission) != {"suite", "packet_sha256", "agent", "model", "configuration", "answers"}:
        raise ValueError("Expected suite, packet_sha256, agent, model, configuration and answers")
    for key in ("suite", "packet_sha256", "agent", "model", "configuration"):
        if not isinstance(submission[key], str) or not submission[key].strip() or len(submission[key]) > 200:
            raise ValueError(f"{key} must be a non-empty string of at most 200 characters")
    suite = submission["suite"]
    if submission["packet_sha256"] != packet(suite)["packet_sha256"]:
        raise ValueError("Packet digest does not match the current suite")
    answers = submission["answers"]
    ids = {task[0] for task in TASKS[suite]}
    if not isinstance(answers, dict) or not answers.keys() <= ids:
        raise ValueError("Answers must be keyed by known question IDs")
    for answer in answers.values():
        if not isinstance(answer, dict) or set(answer) != {"value", "evidence"} or any(
            not isinstance(value, str) or len(value) > 200 for value in answer.values()
        ) or not answer["value"].strip():
            raise ValueError("Each answer requires a short value and a source evidence ID")
    evidence = {row["id"]: row for row in records() if "excerpt" in row}
    details = []
    for tid, ident, _, expected, start, end in TASKS[suite]:
        answer = answers.get(tid)
        row = evidence.get(answer["evidence"]) if answer else None
        correct = bool(answer and answer["value"].strip().casefold() == expected.casefold())
        supported = bool(row and row["artifact"] == ident and row["line_start"] <= start <= end <= row["line_end"])
        verdict = "abstained" if answer is None else "incorrect" if not correct else "verified" if supported else "unverified"
        details.append({"question": tid, "verdict": verdict, "correct_value": correct, "supported": supported})
    total, attempted = len(details), len(answers)
    verified = sum(item["verdict"] == "verified" for item in details)
    correct = sum(item["correct_value"] for item in details)
    flagged = sum(item["verdict"] in ("incorrect", "unverified") for item in details)
    return {"id": digest({"scorer": SCORER, "submission": submission}), "scorer": SCORER, **submission,
            "metrics": {"verified": verified, "correct": correct, "attempted": attempted, "total": total,
                        "accuracy": correct / total, "coverage": attempted / total,
                        "grounded_precision": verified / attempted if attempted else None,
                        "unsupported_claim_rate": flagged / attempted if attempted else None},
            "details": details}
