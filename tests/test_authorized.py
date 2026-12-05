import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from reax.authorized import excerpt, list_approved, register, remove
from reax.mcp import dispatch


def call(name, **args):
    message = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": name, "arguments": args}}
    result = dispatch(message)["result"]
    contents = result["content"][0]["text"]
    return contents if result.get("isError") else json.loads(contents)


class AuthorizedTests(unittest.TestCase):
    def setUp(self):
        with_temp = tempfile.TemporaryDirectory()
        self.addCleanup(with_temp.cleanup)
        self.root = Path(with_temp.name)
        env = patch.dict(os.environ, {"REAX_DB": str(self.root / "approvals.sqlite3")})
        env.start()
        self.addCleanup(env.stop)

    def test_analysis_and_implementation_brief(self):
        candidate = self.root / "calculator.py"
        candidate.write_text("import math\n\ndef total(value):\n    return math.ceil(value)\n")
        receipt = register(candidate, share_source=True)
        ident = receipt["id"]
        candidate.unlink()
        self.assertEqual(call("list_authorized_artifacts"), [receipt])
        inventory = call("inspect_authorized_artifact", artifact_id=ident)
        self.assertEqual(inventory["dependencies"], ["math"])
        self.assertEqual(inventory["symbols"][0]["name"], "total")
        excerpt_result = call("get_authorized_source", artifact_id=ident, start_line=3, line_count=2)
        self.assertEqual(excerpt_result["lines"], ["def total(value):", "    return math.ceil(value)"])
        brief = call("get_implementation_brief", artifact_id=ident)
        self.assertEqual(brief["evidence"]["sha256"], receipt["sha256"])
        self.assertTrue(any("acceptance tests" in item for item in brief["workflow"]))

    def test_source_is_opt_in_and_revocable(self):
        path = self.root / "logic.ts"
        path.write_text("export const count = 10;\n")
        receipt = register(path, share_source=False)
        ident = receipt["id"]
        self.assertEqual(receipt["format"], "Source text")
        self.assertIn("did not share", call("get_authorized_source", artifact_id=ident, start_line=1, line_count=1))
        self.assertEqual(register(path, share_source=True)["id"], ident)
        self.assertEqual(excerpt(ident, 1, 1)["lines"], ["export const count = 10;"])
        self.assertEqual(remove(ident), {"removed": ident})
        self.assertEqual(list_approved(), [])
        self.assertIn("removed", call("inspect_authorized_artifact", artifact_id=ident))

    def test_client_cannot_supply_a_path_or_register_files(self):
        outside = self.root / "private.py"
        outside.write_text("secret = 'do not share'")
        self.assertIn("identifier", call("inspect_authorized_artifact", artifact_id=str(outside)))
        self.assertIn("Unknown tool", call("authorize", file=str(outside)))
        alias = self.root / "alias.py"
        alias.symlink_to(outside)
        with self.assertRaises(OSError):
            register(alias, share_source=True)
        self.assertEqual(list_approved(), [])

    def test_excerpts_have_bounds(self):
        path = self.root / "long.ts"
        path.write_text("a" * 301 + "\n")
        ident = register(path, share_source=True)["id"]
        self.assertEqual(excerpt(ident, 1, 5)["clipped_lines"], [1])
        self.assertIn("Invalid tool arguments", call("get_authorized_source", artifact_id=ident, start_line=True, line_count=1))
        self.assertIn("40 lines", call("get_authorized_source", artifact_id=ident, start_line=1, line_count=41))
