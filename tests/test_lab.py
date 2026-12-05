import hashlib
from http.server import ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import zipfile

from reax.benchmark import TASKS, digest, packet
from reax.datasets import ROOT, catalog, compare, worker
from reax.evidence import records
from reax.evaluate import evaluate
from reax.http import Handler
from reax.reports import report
from reax.store import knowledge, runs, save_note, save_run


def submission(suite="calibration", answers=None):
    return {"suite": suite, "packet_sha256": packet(suite)["packet_sha256"],
            "agent": "Test control", "model": "Deterministic fixture",
            "configuration": "offline", "answers": answers if answers is not None else {}}


def pe_header(clr=False):
    data = bytearray(512)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 60, 128)
    data[128:132] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", data, 132, 0x8664, 1, 0, 0, 0, 240, 0)
    struct.pack_into("<H", data, 152, 0x20B)
    struct.pack_into("<I", data, 260, 16)
    if clr:
        struct.pack_into("<II", data, 376, 0x2000, 72)
    return bytes(data)


class AnalysisTests(unittest.TestCase):
    def test_reference_inventory(self):
        rows = catalog()
        self.assertEqual(len(rows), 5)
        self.assertEqual({row["format"] for row in rows}, {"ELF", "Python"})
        self.assertEqual(rows[0]["edges"], [["summarize", "volume"]])
        self.assertEqual(rows[2]["dependencies"], ["libc.so.6"])
        self.assertEqual(rows[2]["sha256"], hashlib.sha256((ROOT / "orbit/orbit.elf").read_bytes()).hexdigest())

    def test_static_source_is_not_executed(self):
        with tempfile.TemporaryDirectory() as temporary:
            marker = Path(temporary) / "executed"
            fixture = f"from pathlib import Path\nPath({str(marker)!r}).touch()\n"
            self.assertEqual(worker("source.py", fixture.encode())["dependencies"], ["pathlib"])
            self.assertFalse(marker.exists())

    def test_worker_denies_file_and_socket_syscalls(self):
        script = """
import socket
from reax.sandbox import isolate
isolate()
for action in (lambda: open('/etc/hostname'), socket.socket):
    try:
        action()
    except PermissionError:
        continue
    raise SystemExit(1)
"""
        result = subprocess.run([sys.executable, "-c", script], capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr.decode())

    def test_malformed_input_is_rejected(self):
        for name, body in [("bad.elf", b"\x7fELF"), ("bad.py", b"def"), ("bad.exe", b"MZ"), ("bad.bin", b"unknown")]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                worker(name, body)

    def test_pe_and_managed_identification(self):
        for clr, expected in [(False, "PE"), (True, ".NET")]:
            with self.subTest(format=expected):
                row = worker("reference.exe", pe_header(clr))
                self.assertEqual((row["format"], row["architecture"]), (expected, "x86-64"))

    def test_macho_dylib_reference(self):
        name = b"/usr/lib/libSystem.B.dylib\0"
        length = (24 + len(name) + 7) // 8 * 8
        data = (b"\xcf\xfa\xed\xfe" + struct.pack("<7I", 0x100000C, 0, 2, 1, length, 0, 0) +
                struct.pack("<6I", 12, length, 24, 0, 0, 0) + name.ljust(length - 24, b"\0"))
        row = worker("reference", data)
        self.assertEqual((row["format"], row["architecture"]), ("Mach-O", "AArch64"))
        self.assertEqual(row["dependencies"], ["/usr/lib/libSystem.B.dylib"])

    def test_java_wasm_and_electron_identification(self):
        jar = io.BytesIO()
        with zipfile.ZipFile(jar, "w") as archive:
            archive.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\n")
        for name, payload, expected in [
            ("module.wasm", b"\0asm\1\0\0\0", "WebAssembly"),
            ("Example.class", b"\xca\xfe\xba\xbe" + struct.pack(">HHH", 0, 61, 1), "Java"),
            ("example.jar", jar.getvalue(), "Java"),
            ("package.json", b'{"name":"lab-app","devDependencies":{"electron":"31"}}', "Electron"),
        ]:
            with self.subTest(name=name):
                self.assertEqual(worker(name, payload)["format"], expected)

    def test_compare_versions_and_evidence(self):
        result = compare("meter-10", "meter-11")
        self.assertEqual(result["symbols_changed"], ["summarize", "volume"])
        self.assertIn("+from statistics import median", result["diff"])
        self.assertEqual(len({record["id"] for record in records()}), len(records()))
        with self.assertRaises(ValueError):
            compare("meter-10", "orbit-10")


class ResearchTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        env = patch.dict(os.environ, {"REAX_DB": str(Path(temporary.name) / "lab.db")})
        env.start()
        self.addCleanup(env.stop)

    def test_packet_pinned_and_dataset_splits_independent(self):
        pack = packet("behavior")
        tag = pack.pop("packet_sha256")
        self.assertEqual(tag, digest(pack))
        self.assertTrue(all(set(q) == {"id", "artifact", "question"} for q in pack["questions"]))
        development = {row["name"] for row in packet("calibration")["references"]}
        self.assertTrue(development.isdisjoint(row["name"] for row in pack["references"]))

    def test_every_answer_can_be_grounded(self):
        for suite, tasks in TASKS.items():
            anchors = records()
            answers = {}
            for task, artifact, _, value, start, end in tasks:
                evidence = next(row for row in anchors if row["artifact"] == artifact and
                                row.get("line_start", 9999) <= start <= end <= row["line_end"])
                answers[task] = {"value": value, "evidence": evidence["id"]}
            with self.subTest(suite=suite):
                self.assertEqual(evaluate(submission(suite, answers))["metrics"]["grounded_precision"], 1)

    def test_metrics_and_receipt_roundtrip(self):
        row = evaluate(submission(answers={
            "M01": {"value": " valueerror ", "evidence": "meter-11:L8-L11"},
            "M02": {"value": "median", "evidence": "meter-10:L12-L13"},
        }))
        self.assertEqual([item["verdict"] for item in row["details"]], ["verified", "unverified", "abstained"])
        self.assertEqual(row["metrics"]["accuracy"], 2 / 3)
        self.assertEqual(row["metrics"]["coverage"], 2 / 3)
        self.assertEqual(row["metrics"]["unsupported_claim_rate"], .5)
        self.assertEqual(save_run(row), save_run(row))
        self.assertEqual(len(runs()), 1)
        self.assertIn(row["id"], report())

    def test_wrong_answer_and_abstention(self):
        self.assertIsNone(evaluate(submission())["metrics"]["grounded_precision"])
        result = evaluate(submission(answers={"M01": {"value": "TypeError", "evidence": "meter-11:L8-L11"}}))
        self.assertEqual(result["details"][0]["verdict"], "incorrect")
        self.assertEqual(result["metrics"]["unsupported_claim_rate"], 1)

    def test_wrong_packet_and_bad_answers(self):
        with self.assertRaises(ValueError):
            evaluate({**submission(), "packet_sha256": "stale"})
        with self.assertRaises(ValueError):
            evaluate(submission(answers={"UNKNOWN": {"value": "1", "evidence": "unverified"}}))

    def test_notes_are_local_and_editable(self):
        save_note("meter-11:inventory", "Review dependencies")
        self.assertEqual(knowledge()[0]["note"], "Review dependencies")
        save_note("meter-11:inventory", "")
        self.assertEqual(knowledge()[0]["note"], "")

    def test_http_workspace_inspect_and_score(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}"
                with urlopen(base + "/api/workspace", timeout=5) as response:
                    self.assertEqual(len(json.load(response)["artifacts"]), 5)
                with self.assertRaises(HTTPError) as error:
                    urlopen(Request(base + "/api/workspace", headers={"Host": "invalid.example"}), timeout=5)
                self.assertEqual(error.exception.code, 403)
                headers = {"X-Reax-Request": "1", "X-Reax-Filename": "example.py"}
                with self.assertRaises(HTTPError) as error:
                    urlopen(Request(base + "/api/inspect", b"import math", headers), timeout=5)
                self.assertEqual(error.exception.code, 400)
                headers["X-Reax-Authorized"] = "yes"
                with urlopen(Request(base + "/api/inspect", b"import math", headers), timeout=5) as response:
                    self.assertEqual(json.load(response)["dependencies"], ["math"])
                body = json.dumps(submission()).encode()
                with urlopen(Request(base + "/api/runs", body, headers), timeout=5) as response:
                    self.assertEqual(response.status, 201)
                with urlopen(base + "/api/report", timeout=5) as response:
                    self.assertIn(b"Test control", response.read())
            finally:
                server.shutdown()
                thread.join()

    def test_mcp_stdio_roundtrip(self):
        requests = [
            {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
             "params": {"name": "get_packet", "arguments": {"suite": "behavior"}}},
        ]
        result = subprocess.run([sys.executable, "-m", "reax", "mcp"], text=True, capture_output=True,
                                input="\n".join(map(json.dumps, requests)) + "\n", timeout=8, check=True)
        a, b, c = map(json.loads, result.stdout.splitlines())
        self.assertEqual(a["result"]["protocolVersion"], "2025-06-18")
        tool_names = {tool["name"] for tool in b["result"]["tools"]}
        self.assertIn("get_packet", tool_names)
        self.assertIn("inspect_authorized_artifact", tool_names)
        self.assertEqual(json.loads(c["result"]["content"][0]["text"])["suite"], "behavior")
