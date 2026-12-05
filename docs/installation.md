# Installation and operation

Use Linux with a kernel that supports seccomp filters, Python 3.11 or later, and libseccomp 2. Debian and Ubuntu package the runtime as `libseccomp2`. Start from a checkout and run:

```sh
python -m reax serve
```

The dashboard uses loopback on port 3000 by default. From a Python virtual environment, `python -m pip install .` installs the `reax` console command and bundles the dashboard and verified reference files. The build uses setuptools. Runtime Python packages beyond the standard library are unnecessary.

By default, the database is `.reax/lab.sqlite3` relative to the process working directory. Set `REAX_DB` to an absolute, private path to share a workspace between local entry points. Back up or move the stopped application's SQLite database as needed. Uploaded artifacts are ephemeral. Annotated evidence and answer receipts are persistent.

## Stdio MCP

For Codex CLI, run `python -m reax connect-codex` from the checkout. This registers the stdio process in your local Codex profile and pins the database path. Start a new Codex session after registration. [Guia em português](codex.pt.md)

Register a local stdio server with your client's server configuration. Use absolute paths and set the database explicitly so the dashboard and client share the intended workspace.

```json
{
  "mcpServers": {
    "reax-lab": {
      "command": "/absolute/path/to/venv/bin/reax",
      "args": ["mcp"],
      "env": { "REAX_DB": "/absolute/private/path/lab.sqlite3" }
    }
  }
}
```

For clients without a JSON registry, use the same command, arguments and environment in the native MCP settings. Supported protocol revisions are `2025-06-18` and `2024-11-05`. The server implements initialization, ping, tools/list and tools/call. Tools expose local references, evidence, experiments, benchmark packets, reports and operator-approved artifact evidence. Give MCP access only to clients you trust with the selected workspace data.

If the worker reports that the sandbox is unavailable, install the system runtime or enable Linux seccomp filtering in your runner. Verify with `python -m unittest discover -s tests -v`.
