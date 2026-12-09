#!/usr/bin/env python3
import argparse
import json
from pathlib import Path

MEM_SIZE = 1 << 20
OP_LOAD_CONST = 0
OP_GE = 1
OP_READ = 2
OP_WRITE = 6


def fit(name, value, bits):
    if not isinstance(value, int) or value < 0 or value >= (1 << bits):
        raise ValueError(f"{name}={value!r} does not fit in {bits} bits")


def build_ir(program):
    if isinstance(program, dict):
        program = program["program"]
    ir = []
    for idx, ins in enumerate(program):
        op = ins.get("op")
        if op in ("load_const", "load"):
            fit("addr", ins["addr"], 22)
            fit("value", ins["value"], 28)
            ir.append({"index": idx, "op": "load_const", "A": 0,
                       "B": ins["addr"], "C": ins["value"], "size": 7})
        elif op in ("read", "read_mem"):
            fit("dst", ins["dst"], 22)
            fit("ptr", ins["ptr"], 22)
            ir.append({"index": idx, "op": "read", "A": 2,
                       "B": ins["dst"], "C": ins["ptr"], "size": 6})
        elif op in ("write", "write_mem"):
            fit("base_ptr", ins["base_ptr"], 22)
            fit("src", ins["src"], 22)
            fit("offset", ins["offset"], 14)
            ir.append({"index": idx, "op": "write", "A": 6,
                       "B": ins["base_ptr"], "C": ins["src"],
                       "D": ins["offset"], "size": 8})
        elif op in ("ge", "cmp_ge", ">="):
            fit("rhs_addr", ins["rhs_addr"], 22)
            fit("lhs_addr", ins["lhs_addr"], 22)
            fit("dst", ins["dst"], 22)
            ir.append({"index": idx, "op": "ge", "A": 1,
                       "B": ins["rhs_addr"], "C": ins["lhs_addr"],
                       "D": ins["dst"], "size": 9})
        else:
            raise ValueError(f"Unknown operation #{idx}: {op!r}")
    return ir


def print_ir(ir):
    for x in ir:
        parts = [f"A={x['A']}"]
        for f in ("B", "C", "D"):
            if f in x:
                parts.append(f"{f}={x[f]}")
        print(f"{x['index']:04d} {x['op']:10s}\
               size={x['size']} " + " ".join(parts))


def cmd_assemble(args):
    program = json.loads(Path(args.source).read_text(encoding="utf-8"))
    binary, ir = assemble(program)
    Path(args.output).write_bytes(binary)
    if args.test:
        print("Intermediate representation:")
        print_ir(ir)
        print("Machine code bytes:")
        print(" ".join(f"{b:02X}" for b in binary))
    print(f"Binary size: {len(binary)} bytes")


def pack_le(value, size):
    return int(value).to_bytes(size, "little", signed=False)


def enc_load_const(i):
    return pack_le((i["addr"] << 3) | (i["value"] << 25), 7)


def enc_read(i):
    return pack_le(2 | (i["dst"] << 3) | (i["ptr"] << 25), 6)


def enc_write(i):
    return pack_le(6 | (i["base_ptr"] << 3)
                   | (i["src"] << 25) | (i["offset"] << 47), 8)


def enc_ge(i):
    return pack_le(1 | (i["rhs_addr"] << 3)
                   | (i["lhs_addr"] << 25) | (i["dst"] << 47), 9)


ENCODERS = {
    "load_const": ("load_const", enc_load_const),
    "read":       ("read",       enc_read),
    "write":      ("write",      enc_write),
    "ge":         ("ge",         enc_ge),
}


def assemble(program):
    if isinstance(program, dict):
        program = program["program"]
    binary, ir = bytearray(), []
    for idx, ins in enumerate(program):
        op = ins.get("op")
        key = ("load_const" if op in ("load_const", "load")
               else "read"     if op in ("read", "read_mem")
               else "write"    if op in ("write", "write_mem")
               else "ge"       if op in ("ge", "cmp_ge", ">=")
               else None)
        if key is None:
            raise ValueError(f"Unknown operation #{idx}: {op!r}")
        name, fn = ENCODERS[key]
        binary.extend(fn(ins))
    ir = build_ir(program)
    return bytes(binary), ir


def read_u32(mem, addr):
    if addr < 0 or addr + 4 > len(mem):
        raise ValueError(f"Reading is out of memory bounds: {addr}")
    return int.from_bytes(mem[addr:addr + 4], "little")


def write_u32(mem, addr, value):
    if addr < 0 or addr + 4 > len(mem):
        raise ValueError(f"Writing is out of memory bounds: {addr}")
    mem[addr:addr + 4] = (value & 0xFFFFFFFF).to_bytes(4, "little")


def _exec_load_const(mem, pc, prog_len):
    if pc + 7 > prog_len:
        raise ValueError("Truncated operation load_const")
    val = int.from_bytes(mem[pc:pc + 7], "little")
    B = (val >> 3) & 0x3FFFFF
    C = (val >> 25) & 0x0FFFFFFF
    write_u32(mem, B, C)
    return 7, f"load_const B={B} C={C}"


def _exec_read(mem, pc, prog_len):
    if pc + 6 > prog_len:
        raise ValueError("Truncated operation read")
    val = int.from_bytes(mem[pc:pc + 6], "little")
    B = (val >> 3) & 0x3FFFFF
    C = (val >> 25) & 0x3FFFFF
    ptr = read_u32(mem, C)
    operand = read_u32(mem, ptr)
    write_u32(mem, B, operand)
    return 6, f"read B={B} C={C} (ptr={ptr})"


def _exec_write(mem, pc, prog_len):
    if pc + 8 > prog_len:
        raise ValueError("Truncated operation write")
    val = int.from_bytes(mem[pc:pc + 8], "little")
    B = (val >> 3) & 0x3FFFFF
    C = (val >> 25) & 0x3FFFFF
    D = (val >> 47) & 0x3FFF
    operand = read_u32(mem, C)
    addr = read_u32(mem, B) + D
    write_u32(mem, addr, operand)
    return 8, f"write B={B} C={C} D={D} (addr={addr})"


def _exec_ge(mem, pc, prog_len):
    if pc + 9 > prog_len:
        raise ValueError("Truncated operation ge")
    val = int.from_bytes(mem[pc:pc + 9], "little")
    B = (val >> 3) & 0x3FFFFF
    C = (val >> 25) & 0x3FFFFF
    D = (val >> 47) & 0x3FFFFF
    lhs = read_u32(mem, C)
    rhs = read_u32(mem, B)
    res = 1 if lhs >= rhs else 0
    return 9, f"ge B={B} C={C} D={D} ({lhs} >= {rhs} -> {res})"


_HANDLERS = {
    OP_LOAD_CONST: _exec_load_const,
    OP_READ:       _exec_read,
    OP_WRITE:      _exec_write,
    OP_GE:         _exec_ge,
}


def decode_and_execute(mem, pc, prog_len):
    a = mem[pc] & 0x7
    handler = _HANDLERS.get(a)
    if handler is None:
        raise ValueError(f"Unknown operation code A={a} at {pc}")
    return handler(mem, pc, prog_len)

def cmd_run(args):
    binary = Path(args.binary).read_bytes()
    if len(binary) > MEM_SIZE:
        raise ValueError("Memory limit reached")
    mem = bytearray(MEM_SIZE)
    mem[:len(binary)] = binary

    pc, steps = 0, 0
    while pc < len(binary):
        size, desc = decode_and_execute(mem, pc, len(binary))
        if args.trace:
            print(f"PC={pc:04X}: {desc}")
        pc += size
        steps += 1
        if steps > args.max_steps:
            raise RuntimeError("Step limit reached")

    if args.range:
        a, b = args.range.split(":")
    else:
        (str(args.start), str(args.end))
    start, end = int(a, 0), int(b, 0)
    with open(args.dump, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
        f.write(f'<memory start="{start}" end="{end}">\n')
        for addr in range(start, end + 1):
            v = mem[addr] if 0 <= addr < MEM_SIZE else 0
            f.write(f'  <byte address="{addr}"\
                     value="{v}" hex="0x{v:02X}"/>\n')
        f.write("</memory>\n")
    print(f"Executed {steps} instructions; dump: {args.dump}")


def main():
    p = argparse.ArgumentParser(description="Ассемблер УВМ, вариант 17")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("assemble")
    a.add_argument("source")
    a.add_argument("output")
    a.add_argument("--test", action="store_true")
    a.set_defaults(func=cmd_assemble)

    r = sub.add_parser("run")
    r.add_argument("binary")
    r.add_argument("dump")
    r.add_argument("--range")
    r.add_argument("--start", type=lambda x: int(x, 0), default=0)
    r.add_argument("--end", type=lambda x: int(x, 0), default=255)
    r.add_argument("--trace", action="store_true")
    r.add_argument("--max-steps", type=int, default=1_000_000)
    r.set_defaults(func=cmd_run)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
