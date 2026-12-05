import ctypes
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from reax.authorized import register
from reax.datasets import ROOT, worker
from reax.mcp import dispatch


FIXTURE = ROOT / "calculator/calculator.elf"
EXPECTED_HASH = "ed9b147aaa181b6c7cb96d6f1e04d342affe19262ef5a57b0ee4807e19fd41e5"


class RecoverTests(unittest.TestCase):
    def test_isolated_worker_reconstructs_from_binary_bytes(self):
        result = worker("opaque", FIXTURE.read_bytes(), decompile=True)
        self.assertEqual(result["sha256"], EXPECTED_HASH)
        self.assertEqual(hashlib.sha256(FIXTURE.read_bytes()).hexdigest(), EXPECTED_HASH)
        self.assertEqual([row["symbol"] for row in result["functions"]], ["calibrate", "coarse", "mix"])
        self.assertTrue(all(row["evidence"]["bytes"] > 0 for row in result["functions"]))

    def test_unsupported_format_and_unknown_instructions(self):
        with self.assertRaisesRegex(ValueError, "PE signature"):
            worker("sample.exe", b"MZ" + bytes(127), decompile=True)
        result = worker("orbit", (ROOT / "orbit/orbit.elf").read_bytes(), decompile=True)
        self.assertEqual(result["functions"], [])
        self.assertGreater(result["skipped_global_functions"], 0)

    def test_mcp_requires_explicit_decompile_permission(self):
        def call(ident):
            result = dispatch({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                               "params": {"name": "get_recovered_code", "arguments": {"artifact_id": ident}}})
            return result["result"]

        with tempfile.TemporaryDirectory() as work, patch.dict(os.environ, {"REAX_DB": str(Path(work) / "lab.db")}):
            ident = register(FIXTURE, share_source=False)["id"]
            self.assertTrue(call(ident)["isError"])
            register(FIXTURE, share_source=False, decompile=True)
            out = json.loads(call(ident)["content"][0]["text"])
            self.assertEqual(out["sha256"], EXPECTED_HASH)
            self.assertEqual(len(out["functions"]), 3)

    @unittest.skipUnless(shutil.which("cc"), "Requires a C compiler")
    def test_recovered_c_matches_compiled_reference(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            standalone = folder / "binary.elf"
            standalone.write_bytes(FIXTURE.read_bytes())
            text = subprocess.check_output([sys.executable, "-m", "reax", "decompile", str(standalone), "--authorized", "--c"],
                                           text=True, timeout=5)
            recovered = folder / "generated.c"
            recovered.write_text(text)
            original_library = folder / "original.so"
            generated_library = folder / "generated.so"
            for filename, library in ((FIXTURE.with_name("calculator.c"), original_library), (recovered, generated_library)):
                subprocess.run(["cc", "-O2", "-shared", "-fPIC", str(filename), "-o", str(library)], check=True, timeout=10)
            # Execute only fresh builds of the Lab's own reference and its restricted reconstruction.
            original = ctypes.CDLL(str(original_library))
            generated = ctypes.CDLL(str(generated_library))
            rng = random.Random(147)
            boundary = [0, 1, 8, 9, 255, 256, 2**31 - 1, 2**31, 2**32 - 1]
            for name, count in (("calibrate", 1), ("coarse", 1), ("mix", 2)):
                before = getattr(original, name)
                after = getattr(generated, "reax_recovered_" + name)
                before.argtypes = after.argtypes = [ctypes.c_uint32] * count
                before.restype = after.restype = ctypes.c_uint32
                for n in boundary:
                    values = (n,) if count == 1 else (n, 2**32 - 1 - n)
                    self.assertEqual(before(*values), after(*values), (name, values))
                for _ in range(250):
                    values = tuple(rng.getrandbits(32) for _ in range(count))
                    self.assertEqual(before(*values), after(*values), (name, values))
