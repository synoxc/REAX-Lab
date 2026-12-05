# Prior art and design decisions

## REA review

Reviewed `morluto/rea` at commit `f8415b168d38344784052048aa8a039706f56667`. REA is a TypeScript/Node analysis orchestrator with CLI and MCP entry points. The pinned checkout separates provider composition, typed contracts and server delivery. The README documents agent setup and routes deep native analysis through external providers such as Ghidra, Hopper, IDA and Kuna. Its docs also cover sessions, evidence, testing and separate verification lanes. [README](https://github.com/morluto/rea/blob/f8415b168d38344784052048aa8a039706f56667/README.md) · [Composition](https://github.com/morluto/rea/tree/f8415b168d38344784052048aa8a039706f56667/src/composition) · [Contracts](https://github.com/morluto/rea/tree/f8415b168d38344784052048aa8a039706f56667/src/contracts) · [MCP server](https://github.com/morluto/rea/tree/f8415b168d38344784052048aa8a039706f56667/src/server)

The project license is MIT. Bundled third-party material has its own notices, and commercial providers require their own licenses. Provider and host support vary, particularly for native decompilation. REA's published MCP catalog experiment uses pinned software, configurations and controls to study harness loading and usage. Those observations cannot establish accuracy on REAX Lab's source questions. The review was performed on the checked-out documentation and source structure. Provider integrations were not executed. [License](https://github.com/morluto/rea/blob/f8415b168d38344784052048aa8a039706f56667/LICENSE) · [Third-party notices](https://github.com/morluto/rea/blob/f8415b168d38344784052048aa8a039706f56667/THIRD_PARTY_NOTICES.md) · [Target matrix](https://github.com/morluto/rea/blob/f8415b168d38344784052048aa8a039706f56667/docs/reference/supported-targets.md) · [Catalog methodology](https://github.com/morluto/rea/blob/f8415b168d38344784052048aa8a039706f56667/docs/mcp-catalog-evaluation.md)

## Other tools

| Tool | Applicability | Decision for v0.1 |
|---|---|---|
| Ghidra | Native disassembly and decompilation through a mature reverse-engineering framework | Keep outside the first release. Its integration and runtime requirements offer little leverage for source-grounded questions in this corpus. [Project](https://github.com/NationalSecurityAgency/ghidra) |
| LIEF | Broad ELF, PE and Mach-O metadata APIs | Candidate for a separately sandboxed future adapter. The shipped scopes use bounded header and table readers with a smaller runtime surface. [Documentation](https://lief.re/doc/latest/) |
| Python AST | Parse Python into structured syntax without importing the target | Use for source imports, definitions and syntactic calls. Record its lexical limits explicitly. [Python documentation](https://docs.python.org/3/library/ast.html) |
| SQLite | Embedded local persistence with transactions | Use for annotations and idempotent experiment receipts without an external database service. [SQLite architecture](https://www.sqlite.org/arch.html) |
| Model Context Protocol | A transport and tool convention shared by agent clients | Start with read-only stdio queries that reuse the same data model as the dashboard and CLI. [Protocol](https://modelcontextprotocol.io/specification/2025-06-18) |

## Contribution

The focus of REAX Lab is a reproducible bridge from format inventory to scored comprehension. It binds a blinded question packet to source hashes and an exact scoring protocol, distinguishes correct values from correctly grounded claims, and groups receipts by compatible protocol. A small corpus makes the claims inspectable from the source with minimal setup. Independent split families and explicit abstentions help avoid conflating coverage with precision.

The scope is deliberately limited to static inspection. File execution, process instrumentation and credentialed agent automation are outside this research design. The recovery adapters reconstruct selected scalar functions from ELF, PE and WebAssembly whose operations fall within explicitly tested subsets. [Code recovery](recovery.md) This architecture makes the experiment inputs transferable while allowing the evaluator and workspace to remain local.
