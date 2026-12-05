# REAX Lab

REAX Lab is a local research platform for inspecting authorized software and measuring how accurately AI agents understand it. The evaluation workflow connects claims to source, records the conditions of each run, and keeps reports tied to the exact benchmark packet and scorer.

## Quick start

On Linux with Python 3.11+ and the system libseccomp runtime installed:

```sh
python -m reax serve
```

Open [the local dashboard](http://127.0.0.1:3000). A reference corpus is included. Uploaded bytes are passed to a restricted static-analysis worker and discarded after inspection. Use software you own or have explicit permission to analyze.

```sh
python -m reax catalog
python -m reax compare meter-10 meter-11
python -m reax inspect reax/reference/orbit/orbit.elf --authorized
python -m reax packet behavior > behavior.json
python -m unittest discover -s tests -v
```

See the [installation guide](docs/installation.md) for wheel installation, database configuration and MCP registration.

## What you can do

- Inspect static metadata and declared dependencies where the adapter supports them. Reconstruct supported functions from Linux ELF x86-64, Windows PE x86-64 and WebAssembly as C. [Code recovery](docs/recovery.md)
- Compare versioned source and structural changes in verified references.
- Trace syntactic calls, open numbered source excerpts, and annotate evidence in a searchable local library.
- Export blinded semantic tasks, import structured answers, and review scores by packet and scorer.
- Export the current inventory and matched experiment results as Markdown.
- Connect Codex to read operator-approved artifacts and export evidence-based implementation briefs. Research data and approved inventories are available through the read-only stdio MCP server.

The corpus contains five artifacts across three reference families. Pulse Meter and Orbit CLI are project-owned. Two published ItsDangerous versions provide real upstream source with preserved BSD notices. ELF and Python have full corpus examples. The remaining adapters provide bounded format-specific metadata and have targeted test fixtures. [Capability matrix](docs/architecture.md#format-coverage) · [Corpus provenance](docs/corpus.md)

## Connect Codex

From the checkout, run `python -m reax connect-codex`, authorize the files you want to make available, then start a new Codex session. [Guia em português](docs/codex.pt.md) · [MCP configuration](docs/installation.md#stdio-mcp)

## Reproduce an experiment

```sh
python -m examples.reproduce
```

This runs a keyed positive control and an abstention control in an isolated temporary database. It prints their actual scores and the generated report. Controls check the scoring pipeline and carry explicit control labels. The initial workspace contains zero model runs. Use the [benchmark protocol](docs/benchmark.md) for collecting and comparing real Codex, Claude Code or other agent submissions.

## Project documentation

- [Research review and architectural decisions](docs/research.md)
- [Architecture, security boundaries and format coverage](docs/architecture.md)
- [Security and vulnerability reporting](SECURITY.md)
- [Contribution guide](CONTRIBUTING.md) and [changelog](CHANGELOG.md)

REAX Lab source is [MIT licensed](LICENSE). Vendored material retains its own [license and attribution](THIRD_PARTY_NOTICES.md).
