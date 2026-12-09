#!/usr/bin/env python3
import argparse
import json
from pathlib import Path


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
        print(f"{x['index']:04d} {x['op']:10s} size={x['size']} " + " ".join(parts))


def cmd_assemble(args):
    program = json.loads(Path(args.source).read_text(encoding="utf-8"))
    ir = build_ir(program)
    if args.test:
        print("Intermediate representation:")
        print_ir(ir)


def main():
    p = argparse.ArgumentParser(description="Ассемблер УВМ, вариант 17")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("assemble")
    a.add_argument("source")
    a.add_argument("output")
    a.add_argument("--test", action="store_true")
    a.set_defaults(func=cmd_assemble)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()