"""Bounded static metadata adapters. Input bytes are treated as data."""
import ast
import encodings.cp437  # zipfile uses this codec lazily for JAR entry names.
import encodings.utf_8_sig
import hashlib
import io
import json
import struct
import sys
import zipfile

MAX_BYTES = 8 * 1024 * 1024
MACHINES = {3: "x86", 40: "ARM", 62: "x86-64", 183: "AArch64", 243: "RISC-V"}
PE_MACHINES = {0x14C: "x86", 0x8664: "x86-64", 0xAA64: "AArch64", 0x1C4: "ARM"}
MACH_CPUS = {7: "x86", 0x1000007: "x86-64", 12: "ARM", 0x100000C: "AArch64"}


def elf(data):
    width, order = data[4:6]
    if width not in (1, 2) or order not in (1, 2) or data[6] != 1:
        raise ValueError("Invalid ELF identification")
    endian = "<" if order == 1 else ">"
    is64 = width == 2

    def unpack(fmt, offset):
        return struct.unpack_from(endian + fmt, data, offset)

    kind, machine, _, entry, phoff, _, _, _, stride, count = unpack(
        "HHIQQQIHHH" if is64 else "HHIIIIIHHH", 16
    )
    if count > 4096 or (count and stride < (56 if is64 else 32)) or phoff + count * stride > len(data):
        raise ValueError("Unsupported ELF program header table")
    loads, dynamic = [], None
    for i in range(count):
        fields = unpack("IIQQQQQQ" if is64 else "IIIIIIII", phoff + i * stride)
        kind_id = fields[0]
        offset, address, size = (fields[2], fields[3], fields[5]) if is64 else (fields[1], fields[2], fields[4])
        if kind_id == 1:
            loads.append((address, offset, size))
        if kind_id == 2:
            dynamic = (offset, size)
    deps = []
    if dynamic:
        start, size = dynamic
        step = 16 if is64 else 8
        if start + size > len(data) or size // step > 8192:
            raise ValueError("Unsupported ELF dynamic table")
        needed, table_address, table_size = [], None, 0
        for offset in range(start, start + size - step + 1, step):
            tag, value = unpack("QQ" if is64 else "II", offset)
            if tag == 0:
                break
            if tag == 1:
                needed.append(value)
            if tag == 5:
                table_address = value
            if tag == 10:
                table_size = value
        if needed:
            table = next((base + table_address - address for address, base, span in loads
                          if table_address is not None and address <= table_address
                          and table_address + table_size <= address + span), None)
            if table is None:
                raise ValueError("ELF string table was not mapped")
            for index in needed:
                deps.append(cstring(data, table + index, table + table_size))
    return "ELF", MACHINES.get(machine, f"Machine {machine}"), {
        "Class": "ELF64" if is64 else "ELF32", "Byte order": "Little endian" if order == 1 else "Big endian",
        "Object type": {1: "Relocatable", 2: "Executable", 3: "Shared object / PIE", 4: "Core"}.get(kind, str(kind)),
        "Entry address": hex(entry), "Program headers": count,
    }, deps


def cstring(data, start, end):
    if not 0 <= start < end <= len(data):
        raise ValueError("Invalid string bounds")
    stop = data.find(b"\0", start, min(end, start + 4096))
    if stop < 0:
        raise ValueError("Unterminated metadata string")
    return data[start:stop].decode("utf-8", errors="replace")


def pe(data):
    start, = struct.unpack_from("<I", data, 60)
    if start < 64 or data[start:start + 4] != b"PE\0\0":
        raise ValueError("Missing PE signature")
    machine, count, _, _, _, length, _ = struct.unpack_from("<HHIIIHH", data, start + 4)
    optional = start + 24
    sections = optional + length
    if count > 96 or sections + 40 * count > len(data):
        raise ValueError("Invalid PE section table")
    width, = struct.unpack_from("<H", data, optional)
    if width not in (0x10B, 0x20B):
        raise ValueError("Unsupported PE optional header")
    directories = optional + (112 if width == 0x20B else 96)
    if directories > sections:
        raise ValueError("Truncated PE optional header")
    directory_count, = struct.unpack_from("<I", data, directories - 4)

    def directory(index):
        if directory_count <= index or directories + (index + 1) * 8 > sections:
            return 0, 0
        return struct.unpack_from("<II", data, directories + index * 8)

    mappings = [struct.unpack_from("<III", data, sections + i * 40 + 12) for i in range(count)]

    def mapped(rva):
        for address, size, offset in mappings:
            if address <= rva < address + size and offset + size <= len(data):
                return offset + rva - address, offset + size
        raise ValueError("Unmapped PE address")

    clr, clr_size = directory(14)
    imports, import_size = directory(1)
    deps = []
    if imports and import_size >= 20:
        position, end = mapped(imports)
        for offset in range(position, min(end, position + import_size, position + 20 * 1024) - 19, 20):
            fields = struct.unpack_from("<IIIII", data, offset)
            if not any(fields):
                break
            deps.append(cstring(data, *mapped(fields[3])))
    return (".NET" if clr and clr_size else "PE"), PE_MACHINES.get(machine, hex(machine)), {
        "Container": "PE32+" if width == 0x20B else "PE32", "Sections": count,
        "CLR directory": "Advertised" if clr and clr_size else "Absent",
    }, deps


def macho(data):
    magic = data[:4]
    endian = "<" if magic[0] in (0xCE, 0xCF) else ">"
    is64 = magic in (b"\xfe\xed\xfa\xcf", b"\xcf\xfa\xed\xfe")
    cpu, _, kind, count, size, _ = struct.unpack_from(endian + "6I", data, 4)
    position = 32 if is64 else 28
    end = position + size
    if end > len(data) or count > 4096:
        raise ValueError("Invalid Mach-O load command table")
    deps = []
    for _ in range(count):
        command, length = struct.unpack_from(endian + "II", data, position)
        if length < 8 or position + length > end:
            raise ValueError("Invalid Mach-O load command size")
        if command & 0x7FFFFFFF in (12, 24, 31, 32, 35):
            if length < 24:
                raise ValueError("Truncated Mach-O dylib command")
            name_offset, = struct.unpack_from(endian + "I", data, position + 8)
            deps.append(cstring(data, position + name_offset, position + length))
        position += length
    return "Mach-O", MACH_CPUS.get(cpu, hex(cpu)), {
        "Class": "64-bit" if is64 else "32-bit", "File type": kind, "Load commands": count,
    }, deps


def python_source(data):
    tree = ast.parse(data.decode("utf-8-sig"))
    dependencies = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            dependencies.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            dependencies.add("." * node.level + (node.module or ""))
    components = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    definitions = {node.name for node in components}
    symbols, edges = [], set()
    for node in components:
        symbols.append({"name": node.name, "start": node.lineno, "end": node.end_lineno,
                        "kind": "class" if isinstance(node, ast.ClassDef) else "function",
                        "digest": hashlib.sha256(ast.dump(node).encode()).hexdigest()})
        for call in ast.walk(node):
            if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id in definitions:
                edges.add((node.name, call.func.id))
    return "Python", "Source", {"Top-level definitions": len(symbols), "Lines": len(data.splitlines())}, dependencies, symbols, sorted(edges)


def identify(name, data):
    if data.startswith(b"\x7fELF"):
        return elf(data)
    if data.startswith(b"MZ"):
        return pe(data)
    if data[:4] in (b"\xfe\xed\xfa\xcf", b"\xcf\xfa\xed\xfe", b"\xfe\xed\xfa\xce", b"\xce\xfa\xed\xfe"):
        return macho(data)
    if data.startswith(b"\0asm") and len(data) >= 8:
        version, = struct.unpack_from("<I", data, 4)
        return "WebAssembly", "Wasm VM", {"Binary version": version}, None
    if data.startswith(b"\xca\xfe\xba\xbe") and len(data) >= 10:
        minor, major, pool = struct.unpack_from(">HHH", data, 4)
        if major >= 45 and pool:
            return "Java", "JVM", {"Class version": f"{major}.{minor}", "Constant pool count": pool}, None
    if data[:4] in (b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca", b"\xca\xfe\xba\xbf", b"\xbf\xba\xfe\xca"):
        return "Mach-O", "Universal", {"Inspection": "Container signature only"}, None
    if name.lower().endswith(".jar") and zipfile.is_zipfile(io.BytesIO(data)):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.namelist()
        classes = sum(entry.endswith(".class") for entry in entries)
        if classes or "META-INF/MANIFEST.MF" in entries:
            return "Java", "JVM", {"Container": "JAR", "Entries": len(entries), "Class entries": classes}, None
    if name.lower().endswith(".py"):
        return python_source(data)
    if name.lower().endswith(".json"):
        manifest = json.loads(data)
        if isinstance(manifest, dict):
            groups = [manifest.get(key, {}) for key in ("dependencies", "devDependencies", "optionalDependencies")]
            if all(isinstance(group, dict) for group in groups) and any("electron" in group for group in groups):
                return "Electron", "Node.js", {"Package": str(manifest.get("name", ""))[:200],
                                                 "Entry": str(manifest.get("main", ""))[:200]}, set().union(*groups)
    raise ValueError("Unsupported artifact format")


def inspect(name, data):
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError("Artifact must be between 1 byte and 8 MiB")
    result = identify(name, data)
    format_name, architecture, metadata, deps = result[:4]
    return {"format": format_name, "architecture": architecture, "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(), "metadata": metadata,
            "dependencies": sorted(set(deps)) if deps is not None else None,
            "symbols": result[4] if len(result) > 4 else [], "edges": result[5] if len(result) > 5 else []}


if __name__ == "__main__":
    from .sandbox import isolate

    mode = sys.argv[2] if len(sys.argv) > 2 else "inspect"
    if mode != "inspect":
        from .recover import Unsupported, recover
        from .recover_wasm import recover_wasm

    try:
        isolate()
    except (OSError, RuntimeError):
        sys.exit("Sandbox unavailable")
    try:
        data = sys.stdin.buffer.read(MAX_BYTES + 1)
        if not 0 < len(data) <= MAX_BYTES:
            raise ValueError("Artifact must be between 1 byte and 8 MiB")
        output = inspect(sys.argv[1], data) if mode != "recover" else {}
        if mode != "inspect":
            try:
                digest = output.get("sha256") or hashlib.sha256(data).hexdigest()
                code = recover_wasm(data) if data.startswith(b"\0asm") else recover(data)
                recovered = {"sha256": digest, **code}
            except Unsupported as exc:
                recovered = {"error": str(exc)}
            if mode == "recover":
                output = recovered
            else:
                output["recovery"] = recovered
        print(json.dumps(output, ensure_ascii=True))
    except (ValueError, SyntaxError, IndexError, struct.error, zipfile.BadZipFile, RecursionError, MemoryError):
        sys.exit("Unsupported or malformed artifact")
