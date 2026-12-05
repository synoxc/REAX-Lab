# Code recovery from compiled artifacts

The worker reconstructs supported functions as C without opening or executing the application. Each result includes the binary SHA-256, adapter version, reconstructed functions, file offsets, byte lengths and a count of skipped candidate functions. The C represents the supported machine operations. Compilation can discard names, comments, types and other information required to recover the exact original source.

| Adapter | Function selection | Supported C reconstruction |
|---|---|---|
| Linux ELF64 x86-64 | Named global functions from the static symbol table. If absent, named dynamic functions with sizes. | Selected 32-bit integer expressions under the System V ABI. Includes arithmetic, bitwise operations and selected conditional moves. |
| Windows PE32+ x86-64 | Named exports mapped to executable sections. Forwarded exports are skipped. | The same selected 32-bit operations under the Microsoft x64 ABI. Validated with a compiled DLL. |
| WebAssembly core v1 | Named function exports in modules without imports. | Selected i32 and i64 expressions including locals, arithmetic, shifts, zero checks and scalar selection. |

Native recovery covers up to two integer inputs and uses at most 96 instruction bytes per function. Wasm covers up to four integer inputs and 512 bytes per function body. Each recovery result contains up to 12 functions. Jumps, calls, native memory operations, complex control flow and whole-application reconstruction are outside this release's scope. A binary can be recognized by the inventory and still have zero recoverable functions. ELF recovery relies on section metadata and symbol names; fully unnamed code is outside the current scope.

## Try it

In the dashboard, choose **Analyze artifact** and select **Also recover C from supported binary functions**. The dashboard can download the C and shows the byte range behind each recovered function. Web uploads are ephemeral.

Use the CLI to export C or authorize a binary for Codex:

```sh
python -m reax decompile reax/reference/portable/calculator.dll --authorized --c
python -m reax authorize reax/reference/portable/calculator.wasm --authorized --decompile
```

The Codex MCP server exposes approved results through `get_recovered_code`. The operator can revoke the saved authorization. [Guia em português](codex.pt.md)

## Rebuild and verify

- [ELF reference source](../reax/reference/calculator/calculator.c). Build using GCC 14.2 and GNU ld 2.44 with `cc -O2 -nostdlib -shared -fno-asynchronous-unwind-tables -Wl,--build-id=none`.
- [PE reference source](../reax/reference/portable/calculator.c) and [export declarations](../reax/reference/portable/calculator.def). On Linux x86-64, compile with GCC 14.2 and convert and link with GNU Binutils 2.44 as shown below.
- [Wasm reference source](../reax/reference/portable/calculator.wat). The shipped module uses the instructions in the WAT file with no custom sections. Compile an equivalent module with `wat2wasm calculator.wat -o calculator.wasm` if WABT is installed.

```sh
work=$(mktemp -d)
cc -O2 -ffreestanding -fno-stack-protector -fno-asynchronous-unwind-tables \
  -c reax/reference/portable/calculator.c -o "$work/calculator.o"
objcopy -R .comment -O pe-x86-64 "$work/calculator.o" "$work/calculator.obj"
ld -mi386pep --dll --no-insert-timestamp -e 0 -o "$work/calculator.dll" \
  "$work/calculator.obj" reax/reference/portable/calculator.def
```

Tests compare compiled C reconstructed from ELF against fresh builds of the trusted reference. PE output is compared with the reference arithmetic and selection formulas. WebAssembly output is compared against Node's WebAssembly engine running the bundled trusted module. A separate test strips the ELF fixture and verifies recovery through dynamic symbols.

```sh
python -m unittest discover -s tests -v
python -m examples.measure_recovery
```

The speed measurement compares two isolated workers with one isolated worker for combined inventory and recovery of the same PE fixture. It alternates order over 25 pairs, checks identical results before timing, and reports medians. Time depends on the system and artifact.
