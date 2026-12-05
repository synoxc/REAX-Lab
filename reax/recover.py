"""Reconstruct selected straight-line x86-64 arithmetic functions as C."""
from bisect import bisect_right
import re
import struct

SYSTEM_V = (7, 6)
WINDOWS_X64 = (1, 2)
HEADER = "#include <stdint.h>"
MAX_FUNCTIONS = 12
BINARY = {0x01: "+", 0x09: "|", 0x21: "&", 0x29: "-", 0x31: "^"}
CONDITIONS = {2: "<", 3: ">=", 4: "==", 5: "!=", 6: "<=", 7: ">", 12: "<", 13: ">=", 14: "<=", 15: ">"}
IMMEDIATE = {0: "+", 1: "|", 4: "&", 5: "-", 6: "^"}


class Unsupported(ValueError):
    """The selected instruction stream or container is outside the adapter scope."""


def render_integer(value):
    return f"{value & 0xFFFFFFFF}u"


def reconstruct(code, inputs=SYSTEM_V, *, exact=True):
    # ABI integer arguments and return value; 32-bit uses wraparound.
    registers = {index: f"arg{number}" for number, index in enumerate(inputs, 1)}
    position = 0
    comparison = None

    def read(size=1, signed=False):
        nonlocal position
        if position + size > len(code):
            raise Unsupported("Truncated instruction")
        value = int.from_bytes(code[position:position + size], "little", signed=signed)
        position += size
        return value

    def reg(index):
        if index not in registers:
            raise Unsupported("Operand depends on an unsupported or uninitialized register")
        return registers[index]

    def assign(index, expr):
        if index in (3, 4, 5) or len(expr) > 1024:
            raise Unsupported("Unsupported destination or expression")
        registers[index] = expr

    def operation(index, operator, rhs):
        assign(index, f"({reg(index)} {operator} {rhs})")

    while position < len(code):
        opcode = read()
        if opcode == 0xC3 and (not exact or position == len(code)):
            return reg(0), position
        if opcode == 0x90:
            continue
        if opcode == 0xF3 and code[position:position + 3] == b"\x0f\x1e\xfa":
            position += 3
            continue
        if 0xB8 <= opcode <= 0xBF:
            assign(opcode - 0xB8, render_integer(read(4)))
            continue
        if opcode not in (0x8D, 0x89, 0x8B, 0x81, 0x83, 0xC1, 0xD1, 0x69, 0x6B,
                          0x39, 0x3B, 0x85, 0x0F, *BINARY):
            raise Unsupported("Instruction is outside the scalar arithmetic subset")
        extension = read() if opcode == 0x0F else None
        operand = read()
        mode, operation_id, target = operand >> 6, (operand >> 3) & 7, operand & 7
        if opcode == 0x8D:
            if mode == 3:
                raise Unsupported("Unsupported address expression")
            terms = []
            if target == 4:
                sib = read()
                scale, index, target = 1 << (sib >> 6), (sib >> 3) & 7, sib & 7
                if index != 4:
                    terms.append(f"{reg(index)} * {scale}u" if scale != 1 else reg(index))
            if mode == 0 and target == 5:
                raise Unsupported("Address expression depends on a location")
            terms.insert(0, reg(target))
            if mode:
                offset = read(1 if mode == 1 else 4, signed=True)
                terms.append(f"- {abs(offset)}u" if offset < 0 else f"+ {offset}u")
                assign(operation_id, f"({' + '.join(terms[:-1])} {terms[-1]})")
            else:
                assign(operation_id, f"({' + '.join(terms)})")
            continue
        if mode != 3:
            raise Unsupported("Memory operands are outside the scalar arithmetic subset")
        if opcode == 0x89:
            assign(target, reg(operation_id))
        elif opcode == 0x8B:
            assign(operation_id, reg(target))
        elif extension == 0xB6:
            if target > 3:
                raise Unsupported("Unsupported byte register")
            assign(operation_id, f"({reg(target)} & 255u)")
        elif extension is not None and 0x40 <= extension <= 0x4F:
            condition = extension - 0x40
            if comparison is None or condition not in CONDITIONS:
                raise Unsupported("Unsupported conditional move")
            left, right = comparison
            if condition >= 12:
                left = f"({left} ^ UINT32_C(2147483648))"
                right = f"({right} ^ UINT32_C(2147483648))"
            assign(operation_id, f"(({left} {CONDITIONS[condition]} {right}) ? {reg(target)} : {reg(operation_id)})")
        elif opcode in (0x39, 0x3B, 0x85):
            left, right = reg(target), reg(operation_id)
            if opcode == 0x39:
                comparison = (left, right)
            elif opcode == 0x3B:
                comparison = (right, left)
            else:
                comparison = (f"({left} & {right})", "0u")
        elif opcode in BINARY:
            comparison = None
            if target == operation_id and opcode in (0x29, 0x31):
                assign(target, "0u")
            else:
                operation(target, BINARY[opcode], reg(operation_id))
        elif opcode in (0x69, 0x6B):
            comparison = None
            constant = render_integer(read(4 if opcode == 0x69 else 1, signed=True))
            assign(operation_id, f"({reg(target)} * {constant})")
        elif opcode in (0x81, 0x83):
            constant = render_integer(read(4 if opcode == 0x81 else 1, signed=True))
            if operation_id == 7:
                comparison = (reg(target), constant)
            elif operation_id in IMMEDIATE:
                comparison = None
                operation(target, IMMEDIATE[operation_id], constant)
            else:
                raise Unsupported("Unsupported immediate operation")
        elif opcode in (0xC1, 0xD1) and operation_id in (4, 5):
            comparison = None
            amount = read() & 31 if opcode == 0xC1 else 1
            operation(target, "<<" if operation_id == 4 else ">>", render_integer(amount))
        else:
            raise Unsupported("Instruction operands are outside the scalar arithmetic subset")
    raise Unsupported("Missing supported return")


def c_identifier(name):
    return bool(re.fullmatch(r"[a-zA-Z_][a-zA-Z_0-9]{0,62}", name))


def c_function(name, expression, signature, start, length, locator):
    params = ", ".join(f"uint{width}_t arg{i}" for i, width in enumerate(signature[:-1], 1)) or "void"
    return {"symbol": name,
            "source": f"uint{signature[-1]}_t reax_recovered_{name}({params}) {{\n    return {expression};\n}}",
            "evidence": {"file_offset": start, "bytes": length, "locator": locator}}


def native_function(name, expression, start, length, locator):
    used = 2 if "arg2" in expression else 1 if "arg1" in expression else 0
    return c_function(name, expression, (32,) * (used + 1), start, length, locator)


def receipt(adapter, functions, skipped, assumptions):
    return {"adapter": adapter, "functions": sorted(functions, key=lambda row: row["symbol"]),
            "skipped_global_functions": skipped, "assumptions": assumptions, "header": HEADER}


def recover_elf(data):
    if data[:7] != b"\x7fELF\x02\x01\x01" or len(data) < 64:
        raise Unsupported("Code recovery requires a little-endian ELF64 x86-64 binary")
    kind, machine = struct.unpack_from("<HH", data, 16)
    if kind not in (2, 3) or machine != 62:
        raise Unsupported("Code recovery requires an x86-64 ELF executable or shared library")
    section_offset, = struct.unpack_from("<Q", data, 40)
    stride, count = struct.unpack_from("<HH", data, 58)
    if not 0 < count <= 4096 or stride != 64 or section_offset + stride * count > len(data):
        raise Unsupported("Missing or unsupported ELF section table")
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, section_offset + i * stride) for i in range(count)]
    table = next((section for section in sections if section[1] == 2), None)
    if table is None:
        table = next((section for section in sections if section[1] == 11), None)
    if table is None:
        raise Unsupported("No static or dynamic ELF function symbol table")
    locator = "ELF static symbol" if table[1] == 2 else "ELF dynamic symbol"
    position, size, link, entry_size = table[4], table[5], table[6], table[9]
    if entry_size != 24 or size % entry_size or size // entry_size > 8192 or (
        position + size > len(data) or link >= count or sections[link][1] != 3
    ):
        raise Unsupported("Unsupported ELF symbol table")
    names_at, names_size = sections[link][4:6]
    if names_at + names_size > len(data):
        raise Unsupported("Unsupported ELF symbol name table")

    functions, seen = [], set()
    skipped = 0
    for offset in range(position, position + size, entry_size):
        name_at, info, _, index, address, length = struct.unpack_from("<IBBHQQ", data, offset)
        if info != 0x12 or not 0 < index < count:
            continue
        if name_at >= names_size:
            raise Unsupported("Invalid symbol name index")
        name_start = names_at + name_at
        name_end = data.find(b"\0", name_start, min(names_at + names_size, name_start + 65))
        name = data[name_start:name_end].decode("ascii", errors="replace") if name_end >= 0 else ""
        if not c_identifier(name) or name in seen:
            skipped += 1
            continue
        seen.add(name)
        section = sections[index]
        relative = address - section[3]
        start = section[4] + relative
        if not (section[1] == 1 and section[2] & 6 == 6 and 0 <= relative
                and 0 < length <= 96 and relative + length <= section[5] and start + length <= len(data)):
            skipped += 1
            continue
        if len(functions) == MAX_FUNCTIONS:
            skipped += 1
            continue
        try:
            expression, consumed = reconstruct(data[start:start + length])
        except Unsupported:
            skipped += 1
            continue
        functions.append(native_function(name, expression, start, consumed, locator))
    return receipt("elf-x86-64-u32-v2", functions, skipped,
                   "Straight-line System V integer operations. Original types and source text are unknown.")


def recover_pe(data):
    if len(data) < 64 or data[:2] != b"MZ":
        raise Unsupported("Code recovery requires a PE32+ x86-64 image")
    pe, = struct.unpack_from("<I", data, 60)
    if pe < 64 or pe + 24 > len(data) or data[pe:pe + 4] != b"PE\0\0":
        raise Unsupported("Missing PE signature")
    machine, count, _, _, _, opt_size, _ = struct.unpack_from("<HHIIIHH", data, pe + 4)
    optional = pe + 24
    section_table = optional + opt_size
    if machine != 0x8664 or not 1 <= count <= 96 or opt_size < 120 or section_table + count * 40 > len(data):
        raise Unsupported("Unsupported PE32+ x86-64 header")
    magic, = struct.unpack_from("<H", data, optional)
    directories, = struct.unpack_from("<I", data, optional + 108)
    export, export_size = struct.unpack_from("<II", data, optional + 112)
    if magic != 0x20B or not directories or not export or export_size < 40:
        raise Unsupported("No supported PE export directory")
    sections = []
    for i in range(count):
        fields = struct.unpack_from("<6I2HI", data, section_table + 40 * i + 8)
        virtual, address, size, offset = fields[:4]
        if size and offset + size <= len(data):
            sections.append((address, min(virtual or size, size), offset, fields[-1]))

    def mapping(rva, size=1, executable=False):
        for address, extent, offset, flags in sections:
            if address <= rva and rva + size <= address + extent and (not executable or flags & 0x20000000):
                return offset + rva - address, address + extent - rva
        raise Unsupported("Unmapped PE export address")

    export_pos, _ = mapping(export, 40)
    targets_n, names_n, targets_rva, names_rva, ordinals_rva = struct.unpack_from("<5I", data, export_pos + 20)
    if not (0 < names_n <= 4096 and 0 < targets_n <= 4096):
        raise Unsupported("No supported named PE exports")
    targets_at, _ = mapping(targets_rva, targets_n * 4)
    names_at, _ = mapping(names_rva, names_n * 4)
    ordinals_at, _ = mapping(ordinals_rva, names_n * 2)
    targets = struct.unpack_from(f"<{targets_n}I", data, targets_at)
    starts = sorted(set(targets))
    seen = set()
    functions, skipped = [], 0
    for i in range(names_n):
        name_rva, = struct.unpack_from("<I", data, names_at + i * 4)
        ordinal, = struct.unpack_from("<H", data, ordinals_at + i * 2)
        if ordinal >= targets_n:
            raise Unsupported("Invalid PE export ordinal")
        rva = targets[ordinal]
        if not rva or export <= rva < export + export_size or len(functions) == MAX_FUNCTIONS:
            skipped += 1
            continue
        name_pos, name_space = mapping(name_rva)
        end = data.find(b"\0", name_pos, name_pos + min(name_space, 64))
        name = data[name_pos:end].decode("ascii", errors="replace") if end >= 0 else ""
        if not c_identifier(name) or name in seen:
            skipped += 1
            continue
        seen.add(name)
        try:
            start, extent = mapping(rva, executable=True)
            after = bisect_right(starts, rva)
            if after < len(starts):
                extent = min(extent, starts[after] - rva)
            expression, used = reconstruct(data[start:start + min(extent, 96)], WINDOWS_X64, exact=False)
        except Unsupported:
            skipped += 1
            continue
        functions.append(native_function(name, expression, start, used, "PE named export"))
    return receipt("pe-x86-64-u32-v1", functions, skipped,
                   "Straight-line Microsoft x64 integer operations. Original types and source text are unknown.")


def recover(data):
    if data.startswith(b"\x7fELF"):
        return recover_elf(data)
    if data.startswith(b"MZ"):
        return recover_pe(data)
    raise Unsupported("Code recovery supports ELF64, PE32+ x86-64 and WebAssembly core modules")
