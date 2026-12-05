"""Verified reference catalog and constrained analysis worker."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).with_name("reference")
PACKAGE_PARENT = Path(__file__).resolve().parent.parent
REFERENCES = [
    ("meter-11", "Pulse Meter", "1.1", "meter/1.1.py", "9068a3827dada2bd488dfc84fa6e3363a7f158156f4f2614ba918e7015810e0b",
     "Lab reference", "Calibration and batch summaries."),
    ("itsdangerous-220", "ItsDangerous", "2.2.0", "itsdangerous/2.2.0.py", "c304f3e6aff7ccb71a01dba793afef4a84adc06a9859edf4ed997f53ceda4453",
     "Open source", "Encoding module from Pallets ItsDangerous."),
    ("orbit-10", "Orbit CLI", "1.0", "orbit/orbit.elf", "4dc3352d05426e9122aa222357c890b1067efad683bc6e614d3ddb56f0706d6d",
     "Lab reference", "Compiled C reference for phase normalization."),
    ("meter-10", "Pulse Meter", "1.0", "meter/1.0.py", "85deda18fdbb72d815da4daf1b7422af9be9411251166219f4064638424b0f2f",
     "Lab reference", "Original calibration and mean-based summaries."),
    ("itsdangerous-212", "ItsDangerous", "2.1.2", "itsdangerous/2.1.2.py", "a6087ceac9c70bbe9d3cb3429cf96b8d1e526982ff33c1fe81646288b35b8425",
     "Open source", "Earlier encoding module from Pallets ItsDangerous."),
]
ORBIT_SOURCE_DIGEST = "b2e53929bd26e436a651e1d549a49acc5c16af0fb220ec42acb0c022b38940de"
UPSTREAM = {
    "itsdangerous-212": "49d263f60b6f78df8924be51262eeb5216ab1468",
    "itsdangerous-220": "096c8d42545d3b68ea21a4f890fb2b2d8979c0bd",
}
LIMITS = """import resource, runpy, sys
resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
sys.path.insert(0, sys.argv.pop(1))
runpy.run_module('reax.core', run_name='__main__')
"""


def worker(name, data, *, decompile=False, inventory=False):
    args = [sys.executable, "-I", "-B", "-c", LIMITS, str(PACKAGE_PARENT), name]
    if decompile:
        args.append("inspect-and-recover" if inventory else "recover")
    try:
        result = subprocess.run(args, input=data, capture_output=True, timeout=4,
                                env={"LC_ALL": "C.UTF-8"}, cwd="/")
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Static analysis exceeded the time limit") from exc
    if b"Sandbox unavailable" in result.stderr:
        raise RuntimeError("Static-analysis sandbox unavailable. Install libseccomp and allow seccomp filters.")
    if result.returncode or len(result.stdout) > 4 * 1024 * 1024:
        raise ValueError("Unsupported, malformed, or oversized analysis result")
    output = json.loads(result.stdout)
    if decompile and not inventory and "error" in output:
        raise ValueError(output["error"])
    return output


@lru_cache(maxsize=1)
def catalog():
    output = []
    for ident, name, version, path, digest, origin, description in REFERENCES:
        data = (ROOT / path).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise RuntimeError(f"Reference integrity mismatch: {path}")
        source_url = (f"https://github.com/pallets/itsdangerous/blob/{UPSTREAM[ident]}/src/itsdangerous/encoding.py"
                      if ident in UPSTREAM else None)
        output.append({"license": "BSD-3-Clause" if source_url else "MIT", "source_url": source_url,
                       "id": ident, "name": name, "version": version, "origin": origin,
                       "description": description, "file": path.split("/")[-1], **worker(path, data)})
    return output


def artifact(ident):
    return next((row for row in catalog() if row["id"] == ident), None)


def source(ident):
    path = next((row[3] for row in REFERENCES if row[0] == ident), None)
    if path is None:
        raise ValueError("Unknown reference")
    content = (ROOT / ("orbit/orbit.c" if ident == "orbit-10" else path)).read_bytes()
    expected = ORBIT_SOURCE_DIGEST if ident == "orbit-10" else artifact(ident)["sha256"]
    if hashlib.sha256(content).hexdigest() != expected:
        raise RuntimeError(f"Reference source integrity mismatch: {path}")
    return content.decode("utf-8")


def compare(before, after):
    import difflib

    a, b = artifact(before), artifact(after)
    if not a or not b or a["name"] != b["name"] or a["id"] == b["id"]:
        raise ValueError("Choose two distinct versions of the same reference")
    left = {item["name"]: item["digest"] for item in a["symbols"]}
    right = {item["name"]: item["digest"] for item in b["symbols"]}
    dependencies_a, dependencies_b = set(a["dependencies"] or []), set(b["dependencies"] or [])
    return {"before": a["id"], "after": b["id"], "byte_delta": b["bytes"] - a["bytes"],
            "dependencies_added": sorted(dependencies_b - dependencies_a),
            "dependencies_removed": sorted(dependencies_a - dependencies_b),
            "symbols_added": sorted(right.keys() - left.keys()), "symbols_removed": sorted(left.keys() - right.keys()),
            "symbols_changed": sorted(name for name in left.keys() & right.keys() if left[name] != right[name]),
            "diff": "\n".join(difflib.unified_diff(source(before).splitlines(), source(after).splitlines(),
                                                  fromfile=a["version"], tofile=b["version"], lineterm=""))}
