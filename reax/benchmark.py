"""Construct blinded, content-addressed benchmark packets."""
import hashlib
import json

from .datasets import artifact, source
from .evidence import records

PROTOCOL = "reax-semantic-v1"
SUITES = {
    "calibration": {"name": "Calibration changes", "split": "Development", "version": "1.0",
                    "description": "Trace validation and numerical aggregation in Pulse Meter."},
    "behavior": {"name": "Encoding & normalization", "split": "Evaluation", "version": "1.0",
                 "description": "Explain behavior in unseen reference families using source evidence."},
}
# Key data belongs on the evaluator side of the experiment.
TASKS = {
    "calibration": [
        ("M01", "meter-11", "Which exception class is raised for a negative pulse count?", "ValueError", 9, 10),
        ("M02", "meter-11", "Which aggregation function summarizes converted samples?", "median", 15, 15),
        ("M03", "meter-10", "Which aggregation function summarizes converted samples?", "mean", 13, 13),
    ],
    "behavior": [
        ("I01", "itsdangerous-220", "Which single character does base64_encode strip from the end of its result?", "=", 25, 25),
        ("I02", "itsdangerous-220", "Which exception class wraps TypeError and ValueError during base64 decoding?", "BadData", 37, 38),
        ("I03", "itsdangerous-220", "What byte order does the >Q struct declare? Answer big or little.", "big", 44, 44),
        ("O01", "orbit-10", "What integer does normalize_phase(-90) return?", "270", 5, 6),
        ("O02", "orbit-10", "What integer modulus defines the period?", "360", 5, 5),
    ],
}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def packet(suite):
    if suite not in TASKS:
        raise ValueError("Unknown benchmark suite")
    tasks = TASKS[suite]
    ids = dict.fromkeys(task[1] for task in tasks)
    evidence = records()
    content = {"protocol": PROTOCOL, "suite": suite, "version": SUITES[suite]["version"],
               "instructions": "Use the supplied source. Give one short value and one source citation per answer. Omit an answer to abstain. Review evidence before committing to a claim.",
               "references": [{"id": ident, "name": artifact(ident)["name"], "sha256": artifact(ident)["sha256"],
                               "source": source(ident), "evidence_ids": [row["id"] for row in evidence
                                   if row["artifact"] == ident and "excerpt" in row]} for ident in ids],
               "questions": [{"id": tid, "artifact": ident, "question": question}
                             for tid, ident, question, _, _, _ in tasks]}
    return {**content, "packet_sha256": digest(content)}


def summaries():
    return [{"id": key, **suite, "questions": len(TASKS[key]), "packet_sha256": packet(key)["packet_sha256"]}
            for key, suite in SUITES.items()]
