"""Reproduce calibration controls in an isolated temporary database."""
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from reax.benchmark import packet
from reax.evaluate import evaluate
from reax.reports import report
from reax.store import save_run


def main():
    benchmark = packet("calibration")
    config = {"suite": "calibration", "packet_sha256": benchmark["packet_sha256"],
              "agent": "Offline control", "model": "Deterministic fixture"}
    keyed_answers = {
        "M01": {"value": "ValueError", "evidence": "meter-11:L8-L11"},
        "M02": {"value": "median", "evidence": "meter-11:L14-L15"},
        "M03": {"value": "mean", "evidence": "meter-10:L12-L13"},
    }
    with tempfile.TemporaryDirectory() as temporary, patch.dict(
        os.environ, {"REAX_DB": str(Path(temporary) / "control.sqlite3")}
    ):
        for label, answers in [("Keyed positive control", keyed_answers), ("Abstention control", {})]:
            receipt = save_run(evaluate({**config, "configuration": label, "answers": answers}))
            print(json.dumps({"control": label, **receipt["metrics"]}, indent=2))
        print(report())


if __name__ == "__main__":
    main()
