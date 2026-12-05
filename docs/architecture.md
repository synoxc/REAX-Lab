# Architecture

The CLI, web dashboard and stdio MCP server share a Python application layer. The adapters use the Python standard library. SQLite stores annotations and scored receipts in a single local database. No service credentials are required.

| Component | Module | Responsibility |
|---|---|---|
| Core engine | `core.py`, `recover.py`, `sandbox.py` | Read bounded bytes and return format-specific inventory in a constrained process |
| Dataset manager | `datasets.py`, `reference/` | Verify reference hashes, catalog artifacts and compare versions |
| Evidence manager | `evidence.py`, `store.py` | Link inventory and source spans to stable IDs and retain local notes |
| Benchmark runner | `benchmark.py`, CLI and dashboard | Build versioned, blinded packets and bind imports to their digest |
| Evaluation engine | `evaluate.py`, `reports.py` | Score claims, store receipts and group comparable runs |
| MCP server | `mcp.py` | Expose read-only tools over stdio |
| Dashboard | `http.py`, `web/` | Browse, compare, annotate, score and export |
| Verification | `tests/`, `.github/workflows/ci.yml` | Check parsing, isolation, provenance, API and evaluation |

## Data flow

```mermaid
flowchart LR
  A[Authorized artifact bytes] --> B[Restricted static worker]
  B --> C[Inventory]
  D[Hash-verified references] --> B
  D --> E[Evidence records and blinded packets]
  E --> F[Local evaluator]
  G[Agent answer file] --> F
  F --> H[(SQLite receipts)]
  E --> I[Dashboard and read-only MCP]
  C --> I
  H --> I
```

The parent opens explicitly selected files and sends bytes over stdin. The worker starts with a reduced environment, closes inherited descriptors, sets memory and CPU limits and applies a seccomp syscall allowlist before reading bytes. The parent applies an independent deadline. A filter failure stops analysis. No archive entries are extracted to disk. Parsers enforce offsets and bounded table walks where relevant. Source is never imported as a module. See the [security model](../SECURITY.md).

Reference analysis is deterministic for the shipped bytes and supported interpreter range, with a Python AST digest used only for within-environment comparisons. AST schemas can differ across Python versions. Evidence IDs locate a single artifact and line span. Source hashes provide independent provenance for those spans. Experiment receipts are content-addressed by submission and scorer; repeat imports keep the same receipt and creation timestamp.

## Format coverage

| Format | Implemented scope | Verification and limitations |
|---|---|---|
| ELF | Class, byte order, machine, entry, object type, program headers, dynamic `DT_NEEDED` | Compiled Linux x86-64 reference. Selected x86-64 functions can be reconstructed as C using static or dynamic symbols. [Code recovery](recovery.md) |
| PE | Machine, PE width, section count, eager native DLL imports within the declared table | Header fixture for inventory. Selected x86-64 exports can be reconstructed as C. Delay imports and runtime dependency resolution are outside scope. |
| Mach-O | Thin CPU, width, file type and selected dylib commands. Universal signature label. | Thin fixture with dylib command. Universal slices are unparsed. |
| .NET | CLR directory advertisement from a PE header, plus PE metadata | Header fixture. Managed assembly references and IL are unparsed. |
| Java | Class version and constant-pool count from header. JAR central directory counts. | Class header and in-memory JAR fixtures. No bytecode or Maven resolution. |
| Python | UTF-8 source syntax, static imports, top-level definitions and syntactic calls | Four corpus artifacts. Calls may be shadowed at runtime. Dynamic imports and bytecode are outside scope. |
| WebAssembly | Magic and binary version | Minimal inventory fixture. The separate recovery adapter reads exported integer functions in modules without imports. |
| Electron | JSON manifest declaring Electron in package dependencies | Manifest fixture. ASAR and packaged executable inspection are outside scope. |

An empty dependency list means the adapter found no declarations in its supported scope. A null value means dependency inspection is unavailable. Format recognition does not establish that an artifact is loadable or safe to execute.
