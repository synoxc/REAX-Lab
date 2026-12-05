"""Source-backed evidence with stable, artifact-scoped identifiers."""
import hashlib

from .datasets import catalog, source


def source_record(ident, start, end, label):
    content = source(ident)
    return {"id": f"{ident}:L{start}-L{end}", "artifact": ident, "label": label,
            "line_start": start, "line_end": end,
            "excerpt": "\n".join(content.splitlines()[start - 1:end]),
            "source_sha256": hashlib.sha256(content.encode()).hexdigest()}


def records():
    rows = []
    for artifact in catalog():
        ident = artifact["id"]
        rows.append({"id": f"{ident}:inventory", "artifact": ident, "label": "Static inventory",
                     "sha256": artifact["sha256"], "format": artifact["format"], "metadata": artifact["metadata"],
                     "dependencies": artifact["dependencies"]})
        for symbol in artifact["symbols"]:
            rows.append(source_record(ident, symbol["start"], symbol["end"], symbol["name"]))
    rows.append(source_record("itsdangerous-220", 44, 44, "Integer serialization layout"))
    rows.append(source_record("orbit-10", 4, 7, "normalize_phase"))
    rows.append(source_record("orbit-10", 9, 12, "main"))
    return rows
