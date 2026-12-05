"""Reconstruct selected exported WebAssembly integer functions without executing them."""
from .recover import MAX_FUNCTIONS, Unsupported, c_function, c_identifier, receipt

WIDTH = {0x7F: 32, 0x7E: 64}
OPERATORS = {0: "+", 1: "-", 2: "*", 7: "&", 8: "|", 9: "^", 10: "<<", 12: ">>"}


class Reader:
    def __init__(self, data, start=0, end=None):
        self.data = data
        self.pos = start
        self.end = len(data) if end is None else end

    def take(self, length):
        start = self.pos
        if start + length > self.end:
            raise Unsupported("Truncated WebAssembly data")
        self.pos += length
        return start

    def byte(self):
        return self.data[self.take(1)]

    def leb(self, bits=32, *, signed=False):
        result = 0
        for offset in range(0, bits, 7):
            byte = self.byte()
            result |= (byte & 127) << offset
            if byte & 128:
                continue
            if signed and byte & 64:
                result -= 1 << (offset + 7)
            limit = 1 << (bits - signed)
            if (signed and -limit <= result < limit) or (not signed and 0 <= result < limit):
                return result
            break
        raise Unsupported("Invalid WebAssembly integer encoding")

    def count(self, limit=4096):
        result = self.leb()
        if result > limit:
            raise Unsupported("WebAssembly table exceeds recovery limits")
        return result

    def part(self):
        length = self.leb()
        start = self.take(length)
        return Reader(self.data, start, start + length)

    def done(self):
        if self.pos != self.end:
            raise Unsupported("Unexpected trailing WebAssembly data")


def reconstruct(body, params, width):
    local_types = list(params)
    values = [f"arg{i}" for i in range(1, len(params) + 1)]
    for _ in range(body.count(16)):
        units, kind = body.count(16), WIDTH.get(body.byte())
        if kind is None or len(values) + units > 20:
            raise Unsupported("Unsupported WebAssembly locals")
        local_types.extend([kind] * units)
        values.extend([f"UINT{kind}_C(0)"] * units)
    stack = []

    def pop(expected):
        if not stack or stack[-1][0] != expected:
            raise Unsupported("Unexpected WebAssembly value type")
        return stack.pop()[1]

    while body.pos < body.end:
        opcode = body.byte()
        if opcode == 0x0F:
            if body.byte() != 0x0B:
                raise Unsupported("Unsupported control flow after return")
            opcode = 0x0B
        if opcode == 0x0B:
            body.done()
            if len(stack) != 1:
                raise Unsupported("Expected one WebAssembly result")
            return pop(width)
        if opcode == 0x01:
            continue
        if opcode in (0x20, 0x21, 0x22):
            index = body.leb()
            if index >= len(values):
                raise Unsupported("Unrecognized WebAssembly local")
            kind = local_types[index]
            if opcode != 0x20:
                values[index] = pop(kind)
            if opcode != 0x21:
                stack.append((kind, values[index]))
            continue
        if opcode in (0x41, 0x42):
            kind = 32 if opcode == 0x41 else 64
            literal = body.leb(kind, signed=True) & ((1 << kind) - 1)
            stack.append((kind, f"UINT{kind}_C({literal})"))
            continue
        if opcode == 0x1B:
            condition = pop(32)
            if not stack:
                raise Unsupported("Missing WebAssembly select arguments")
            kind = stack[-1][0]
            other, chosen = pop(kind), pop(kind)
            expression = f"({condition} ? {chosen} : {other})"
            if len(expression) > 1024:
                raise Unsupported("WebAssembly expression exceeds recovery limits")
            stack.append((kind, expression))
            continue
        if opcode in (0x45, 0x50):
            kind = 32 if opcode == 0x45 else 64
            expression = f"((uint32_t)({pop(kind)} == 0))"
            if len(expression) > 1024:
                raise Unsupported("WebAssembly expression exceeds recovery limits")
            stack.append((32, expression))
            continue
        if 0x6A <= opcode <= 0x76:
            kind, index = 32, opcode - 0x6A
        elif 0x7C <= opcode <= 0x88:
            kind, index = 64, opcode - 0x7C
        else:
            raise Unsupported("WebAssembly instruction is outside the arithmetic subset")
        if index not in OPERATORS:
            raise Unsupported("WebAssembly operator may trap or uses unsupported signed semantics")
        y, x = pop(kind), pop(kind)
        if index in (10, 12):
            y = f"({y} & UINT{kind}_C({kind - 1}))"
        expression = f"({x} {OPERATORS[index]} {y})"
        if len(expression) > 1024:
            raise Unsupported("WebAssembly expression exceeds recovery limits")
        stack.append((kind, expression))
    raise Unsupported("Missing WebAssembly end instruction")


def recover_wasm(data):
    if data[:8] != b"\0asm\1\0\0\0":
        raise Unsupported("Code recovery requires a WebAssembly core module version 1")
    root = Reader(data, 8)
    types, declarations, exports, bodies = [], [], [], []
    seen_sections = set()
    while root.pos < root.end:
        kind = root.byte()
        section = root.part()
        if kind == 0 or kind not in (1, 2, 3, 7, 10):
            continue
        if kind in seen_sections:
            raise Unsupported("Duplicate WebAssembly section")
        seen_sections.add(kind)
        count = section.count()
        for _ in range(count):
            if kind == 1:
                if section.byte() != 0x60:
                    raise Unsupported("Unsupported WebAssembly type")
                params = tuple(WIDTH.get(section.byte()) for _ in range(section.count(32)))
                results = tuple(WIDTH.get(section.byte()) for _ in range(section.count(8)))
                types.append((params, results))
            elif kind == 2:
                raise Unsupported("WebAssembly recovery currently requires a module without imports")
            elif kind == 3:
                declarations.append(section.leb())
            elif kind == 7:
                identifier = section.part()
                name = data[identifier.pos:identifier.end].decode("utf-8", errors="replace") if identifier.end - identifier.pos <= 63 else ""
                category, index = section.byte(), section.leb()
                if category == 0:
                    exports.append((name, index))
            else:
                bodies.append(section.part())
        section.done()

    if len(declarations) != len(bodies):
        raise Unsupported("WebAssembly function and code counts differ")
    functions, seen_names = [], set()
    skipped = 0
    for name, index in exports:
        if index >= len(bodies) or declarations[index] >= len(types):
            raise Unsupported("Invalid WebAssembly export or type index")
        body = bodies[index]
        params, results = types[declarations[index]]
        if (not c_identifier(name) or name in seen_names or len(params) > 4 or len(results) != 1
                or None in params + results or body.end - body.pos > 512 or len(functions) == MAX_FUNCTIONS):
            skipped += 1
            continue
        seen_names.add(name)
        try:
            expression = reconstruct(Reader(data, body.pos, body.end), params, results[0])
        except Unsupported:
            skipped += 1
            continue
        functions.append(c_function(name, expression, params + results, body.pos, body.end - body.pos,
                                    "WebAssembly exported function"))
    return receipt("wasm-core-integer-v1", functions, skipped,
                   "Straight-line exported i32/i64 functions. Types are rendered as unsigned bit patterns.")
