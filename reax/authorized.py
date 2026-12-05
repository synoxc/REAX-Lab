"""Operator-approved artifact inventories and optional source excerpts."""
import hashlib
import json
import os
import re
import stat

from .core import MAX_BYTES
from .datasets import worker
from .store import connection

MAX_SOURCE = 128 * 1024
SOURCE_SUFFIXES = {".py", ".c", ".h", ".cpp", ".cs", ".go", ".rs", ".java", ".js", ".jsx", ".ts", ".tsx",
                   ".html", ".css", ".json", ".toml"}
SOURCE_ID = re.compile(r"[a-f0-9]{64}")


def read_artifact(path):
    # Do not follow a final symlink or block while opening a named pipe.
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb") as stream:
        file_stat = os.fstat(stream.fileno())
        if not stat.S_ISREG(file_stat.st_mode) or not 0 < file_stat.st_size <= MAX_BYTES:
            raise ValueError("Choose a regular file between 1 byte and 8 MiB")
        data = stream.read(MAX_BYTES + 1)
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError("Choose a regular file between 1 byte and 8 MiB")
    return data


def register(path, share_source, *, decompile=False):
    data = read_artifact(path)
    name = path.name
    source = None
    if path.suffix.lower() in SOURCE_SUFFIXES and len(data) <= MAX_SOURCE:
        try:
            candidate = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            candidate = ""
        if candidate and all(char in "\t\r\n" or char.isprintable() for char in candidate):
            source = candidate
    if share_source and source is None:
        raise ValueError("Source sharing requires a recognized UTF-8 source file of at most 128 KiB")
    try:
        result = worker(name, data, decompile=decompile, inventory=True)
    except ValueError:
        if decompile or source is None or path.suffix.lower() == ".py":
            raise
        result = {"format": "Source text", "architecture": "Unspecified", "bytes": len(data),
                  "sha256": hashlib.sha256(data).hexdigest(),
                  "metadata": {"Extension": path.suffix.lower(), "Lines": len(source.splitlines())},
                  "dependencies": None, "symbols": [], "edges": []}
    if decompile and "error" in result["recovery"]:
        raise ValueError(result["recovery"]["error"])
    ident = hashlib.sha256(os.fsencode(name) + b"\0" + data).hexdigest()
    row = {"id": ident, "file": name, "source_available": share_source, **result}
    with connection() as db:
        db.execute("""INSERT INTO approved VALUES (?, ?, ?)
                      ON CONFLICT(id) DO UPDATE SET inventory=excluded.inventory, source=excluded.source""",
                   (ident, json.dumps(row), source if share_source else None))
    return summary(row)


def summary(row):
    return {**{key: row[key] for key in ("id", "file", "format", "sha256", "source_available")},
            "recovered_code_available": bool((row.get("recovery") or {}).get("functions"))}


def list_approved():
    with connection() as db:
        return [summary(json.loads(row[0])) for row in
                db.execute("SELECT inventory FROM approved ORDER BY rowid DESC LIMIT 100")]


def approved(ident, field="inventory"):
    if not isinstance(ident, str) or not SOURCE_ID.fullmatch(ident):
        raise ValueError("Use the identifier returned by list_authorized_artifacts")
    with connection() as db:
        row = db.execute("SELECT inventory, source FROM approved WHERE id = ?", (ident,)).fetchone()
    if row is None:
        raise ValueError("Artifact has not been authorized or its access was removed")
    return json.loads(row[0]) if field == "inventory" else row[1]


def inspect_approved(artifact_id):
    row = approved(artifact_id)
    row["recovered_code_available"] = bool((row.pop("recovery", None) or {}).get("functions"))
    row["omitted"] = {}
    for key in ("dependencies", "symbols", "edges"):
        items = row[key]
        if items is not None and len(items) > 40:
            row[key] = items[:40]
            row["omitted"][key] = len(items) - 40
    return row


def excerpt(artifact_id, start_line, line_count):
    if type(start_line) is not int or type(line_count) is not int or start_line < 1 or not 1 <= line_count <= 40:
        raise ValueError("Choose a positive starting line and 1 to 40 lines")
    source = approved(artifact_id, "source")
    if source is None:
        raise ValueError("The operator did not share this artifact's source")
    lines = source.splitlines()
    if start_line > len(lines):
        raise ValueError("The starting line is past the end of the source")
    selected = lines[start_line - 1:start_line - 1 + line_count]
    return {"id": artifact_id, "start_line": start_line, "total_lines": len(lines),
            "lines": [line[:300] for line in selected],
            "clipped_lines": [i for i, line in enumerate(selected, start_line) if len(line) > 300]}


def remove(ident):
    with connection() as db:
        if not db.execute("DELETE FROM approved WHERE id = ?", (ident,)).rowcount:
            raise ValueError("Unknown authorized artifact ID")
    return {"removed": ident}


def recovered_code(artifact_id):
    row = approved(artifact_id)
    result = row.get("recovery")
    if result is None:
        raise ValueError("No recovery was requested for this file. Register it with --decompile first")
    return {"id": artifact_id, "file": row["file"], **result}


def project_brief(artifact_id):
    inventory = inspect_approved(artifact_id)
    return {
        "evidence": inventory,
        "workflow": [
            "Identify confirmed behaviors. Cite lines of shared source or byte-range evidence for recovered C. Mark inferences and gaps.",
            "Draft requirements and acceptance tests. Ask the operator for examples of missing behaviors and product decisions.",
            "Implement in a separate project using original code and assets. Reuse designs or assets only with permission.",
            "Test the new implementation against the agreed examples and state which behaviors were verified.",
        ],
    }
