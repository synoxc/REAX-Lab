"""CLI entry point."""
import argparse
import json
import subprocess
from pathlib import Path

from . import mcp
from .authorized import list_approved, read_artifact, register, remove
from .benchmark import packet
from .codex_config import connect
from .datasets import catalog, compare, worker
from .evaluate import evaluate
from .http import serve
from .reports import report
from .store import save_run


def main():
    parser = argparse.ArgumentParser(prog="reax")
    commands = parser.add_subparsers(dest="command", required=True)
    web = commands.add_parser("serve")
    web.add_argument("--host", default="127.0.0.1")
    web.add_argument("--port", type=int, default=3000)
    commands.add_parser("mcp")
    commands.add_parser("connect-codex")
    commands.add_parser("authorized")
    authorize = commands.add_parser("authorize")
    authorize.add_argument("file", type=Path)
    authorize.add_argument("--authorized", action="store_true", required=True)
    authorize.add_argument("--share-source", action="store_true")
    authorize.add_argument("--decompile", action="store_true")
    decompile = commands.add_parser("decompile")
    decompile.add_argument("file", type=Path)
    decompile.add_argument("--authorized", action="store_true", required=True)
    decompile.add_argument("--c", action="store_true", help="Print reconstructed C")
    revoke = commands.add_parser("revoke")
    revoke.add_argument("id")
    commands.add_parser("catalog")
    commands.add_parser("report")
    inspect = commands.add_parser("inspect")
    inspect.add_argument("file", type=Path)
    inspect.add_argument("--authorized", action="store_true", required=True)
    diff = commands.add_parser("compare")
    diff.add_argument("before")
    diff.add_argument("after")
    pack = commands.add_parser("packet")
    pack.add_argument("suite", choices=["calibration", "behavior"])
    score = commands.add_parser("score")
    score.add_argument("submission", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "serve":
            serve(args.host, args.port)
            return
        if args.command == "mcp":
            mcp.serve()
            return
        if args.command == "report":
            print(report(), end="")
            return
        if args.command == "inspect":
            result = worker(args.file.name, read_artifact(args.file.resolve(strict=True)))
        elif args.command == "connect-codex":
            result = connect()
        elif args.command == "authorize":
            result = register(args.file, args.share_source, decompile=args.decompile)
        elif args.command == "decompile":
            result = worker(args.file.name, read_artifact(args.file), decompile=True)
            if args.c:
                if not result["functions"]:
                    raise ValueError("No function is supported by this code recovery adapter")
                print(result["header"], *(fn["source"] for fn in result["functions"]), sep="\n\n")
                return
        elif args.command == "authorized":
            result = list_approved()
        elif args.command == "revoke":
            result = remove(args.id)
        elif args.command == "compare":
            result = compare(args.before, args.after)
        elif args.command == "packet":
            result = packet(args.suite)
        elif args.command == "score":
            with args.submission.open("rb") as stream:
                body = stream.read(128 * 1024 + 1)
            if len(body) > 128 * 1024:
                raise ValueError("Submission exceeds 128 KiB")
            result = save_run(evaluate(json.loads(body)))
        else:
            result = catalog()
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (ValueError, OSError, RuntimeError, RecursionError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f"reax: {exc}\n")


if __name__ == "__main__":
    main()
