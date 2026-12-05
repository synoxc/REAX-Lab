import ctypes
import hashlib
import json
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import unittest

from reax.datasets import ROOT, worker

PE = ROOT / "portable/calculator.dll"
WASM = ROOT / "portable/calculator.wasm"
ELF = ROOT / "calculator/calculator.elf"
MASK32 = 2**32 - 1
MASK64 = 2**64 - 1


def recovered_library(folder, result):
    source = folder / "recovered.c"
    source.write_text("\n\n".join([result["header"], *(row["source"] for row in result["functions"])]))
    library = folder / "recovered.so"
    subprocess.run(["cc", "-O2", "-shared", "-fPIC", str(source), "-o", str(library)], check=True, timeout=10)
    return ctypes.CDLL(str(library))


def fn(library, name, args, result):
    function = getattr(library, f"reax_recovered_{name}")
    function.argtypes, function.restype = args, result
    return function


class PortableRecoveryTests(unittest.TestCase):
    def test_receipts_bound_to_real_fixtures_and_single_worker(self):
        for path, digest, symbols in [
            (PE, "b716fdc9d8cbf184504598b4d46354f0d29c4c272cb6603b90126683d35a96d5", ["blend", "highest", "step"]),
            (WASM, "06282b4bcd5bf84b203df069a74e19b7f842ff5d997f9c38610bbbdfe5051d4b", ["fallback", "scale", "wide"]),
        ]:
            with self.subTest(path=path):
                data = path.read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), digest)
                separate_inventory = worker(path.name, data)
                separate_result = worker(path.name, data, decompile=True)
                combined = worker(path.name, data, decompile=True, inventory=True)
                self.assertEqual(combined.pop("recovery"), separate_result)
                self.assertEqual(combined, separate_inventory)
                self.assertEqual([row["symbol"] for row in separate_result["functions"]], symbols)
                for entry in separate_result["functions"]:
                    span = entry["evidence"]
                    self.assertLessEqual(span["file_offset"] + span["bytes"], len(data))

    @unittest.skipUnless(shutil.which("strip"), "Requires GNU strip")
    def test_elf_with_dynamic_exports_only(self):
        with tempfile.TemporaryDirectory() as work:
            stripped = Path(work) / "stripped.elf"
            subprocess.run(["strip", "--strip-all", "-o", str(stripped), str(ELF)], check=True, timeout=10)
            recovered = worker(stripped.name, stripped.read_bytes(), decompile=True)
            self.assertEqual([row["symbol"] for row in recovered["functions"]], ["calibrate", "coarse", "mix"])
            self.assertEqual({row["evidence"]["locator"] for row in recovered["functions"]}, {"ELF dynamic symbol"})

    def test_rejects_truncated_portable_records(self):
        with self.assertRaisesRegex(ValueError, "Truncated WebAssembly data"):
            worker(WASM.name, WASM.read_bytes()[:-1], decompile=True)
        with self.assertRaises(ValueError):
            worker(PE.name, PE.read_bytes()[:512], decompile=True)

    @unittest.skipUnless(shutil.which("cc"), "Requires a C compiler")
    def test_pe_recovery_matches_reference_formula(self):
        data = PE.read_bytes()
        result = worker(PE.name, data, decompile=True)
        with tempfile.TemporaryDirectory() as work:
            library = recovered_library(Path(work), result)
            blend = fn(library, "blend", [ctypes.c_uint32] * 2, ctypes.c_uint32)
            highest = fn(library, "highest", [ctypes.c_uint32] * 2, ctypes.c_uint32)
            step = fn(library, "step", [ctypes.c_uint32], ctypes.c_uint32)
            rng = random.Random(253)
            for x, y in [(0, MASK32), (MASK32, 0), (0x80000000, 0x7FFFFFFF)] + [
                (rng.getrandbits(32), rng.getrandbits(32)) for _ in range(250)
            ]:
                self.assertEqual(blend(x, y), ((x + 4 * y) & MASK32) ^ 42)
                self.assertEqual(highest(x, y), max(x, y))
                self.assertEqual(step(x), ((x + 11) & MASK32) >> 3)

    @unittest.skipUnless(shutil.which("node") and shutil.which("cc"), "Requires Node.js and a C compiler")
    def test_wasm_recovery_matches_node_on_trusted_module(self):
        result = worker(WASM.name, WASM.read_bytes(), decompile=True)
        runner = """
        const fs = require('fs');
        const wasm = new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(process.argv[1]))).exports;
        const inputs = JSON.parse(fs.readFileSync(0, 'utf8'));
        const result = inputs.map(([a, b]) => [
            wasm.scale(Number(BigInt.asUintN(32, BigInt(a)))) >>> 0,
            wasm.fallback(Number(BigInt.asUintN(32, BigInt(a))), Number(BigInt.asUintN(32, BigInt(b)))) >>> 0,
            BigInt.asUintN(64, wasm.wide(BigInt(a), BigInt(b))).toString(),
        ]);
        process.stdout.write(JSON.stringify(result));
        """
        rng = random.Random(139)
        inputs = [(0, 7), (1, 0), (MASK64, 64), (MASK64, 63), (2**63, 1), (2**63, 65)]
        inputs += [(rng.getrandbits(64), rng.getrandbits(64)) for _ in range(250)]
        expected = json.loads(subprocess.check_output(
            ["node", "-e", runner, str(WASM)], input=json.dumps([[str(x), str(y)] for x, y in inputs]), text=True, timeout=10
        ))
        with tempfile.TemporaryDirectory() as work:
            library = recovered_library(Path(work), result)
            scale = fn(library, "scale", [ctypes.c_uint32], ctypes.c_uint32)
            fallback = fn(library, "fallback", [ctypes.c_uint32] * 2, ctypes.c_uint32)
            wide = fn(library, "wide", [ctypes.c_uint64] * 2, ctypes.c_uint64)
            for (x, y), outputs in zip(inputs, expected):
                self.assertEqual([scale(x), fallback(x, y), str(wide(x, y))], outputs, (x, y))
