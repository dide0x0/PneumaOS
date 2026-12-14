#!/usr/bin/env python3
import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2] / "NafsLogos"
SIMDIR = pathlib.Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(SIMDIR) not in sys.path:
    sys.path.insert(0, str(SIMDIR))

from kernel_host import KernelHost


def print_output(host):
    for line in host.last_output:
        print(line)


def run_boot(host):
    print("=== BOOT ===")
    for block in host.boot():
        if block:
            print(block)
    print("=== BOOT END ===")


def run_ticks(host, n):
    for _ in range(n):
        out = host.tick()
        if out == "reap":
            print("sched reap tick=" + str(host.ticks_total))


def run_demo_ledger(host):
    print("=== DEMO LEDGER ===")
    for pid, pages in ((1, 100), (2, 50)):
        value, fault = host.call("khazina_alloc", [pid, pages])
        print_output(host)
        print("alloc pid=" + str(pid) + " pages=" + str(pages) + " -> " + str(value))
        if fault is not None:
            print("ERR " + fault.kind + " " + fault.message)
    value, fault = host.call("khazina_free", [30])
    print_output(host)
    print("free pages=30 -> " + str(value))
    if fault is not None:
        print("ERR " + fault.kind + " " + fault.message)
    print("=== DEMO END ===")


def process_line(host, line):
    if line == "help":
        host.call("agora_help", [])
        print_output(host)
        return
    if line.startswith("write "):
        parts = line.split(" ", 2)
        if len(parts) < 3:
            print("ERR E_AGORA_SYNTAX write requires name and body")
            return
        value, fault = host.call("fs_write", [parts[1], parts[2]])
        print_output(host)
        if fault is not None:
            print("ERR " + fault.kind + " " + fault.message)
        else:
            print("write " + parts[1] + " -> " + str(value))
        return
    if line.startswith("cat "):
        name = line[4:].strip()
        value, fault = host.call("fs_read", [name])
        print_output(host)
        if fault is not None:
            print("ERR " + fault.kind + " " + fault.message)
        else:
            print("cat " + name + " -> " + str(value))
        return
    if line == "exit":
        print("bye")
        raise SystemExit(0)
    result = host.eval_line(line)
    if isinstance(result, Exception):
        code = getattr(result, "code", type(result).__name__)
        print("ERR " + str(code) + " " + str(result))
        return
    if result.output:
        print(result.stdout)


def run_script(host, path):
    text = pathlib.Path(path).read_text(encoding="utf-8-sig")
    for line in text.replace("\ufeff", "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        process_line(host, line)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pneuma_sim")
    parser.add_argument("--boot", action="store_true")
    parser.add_argument("--ticks", type=int, default=0)
    parser.add_argument("--demo-ledger", action="store_true")
    parser.add_argument("--script", type=str, default=None)
    parser.add_argument("--non-interactive", action="store_true")
    args = parser.parse_args(argv)

    batch = bool(args.ticks or args.demo_ledger or args.script or args.non_interactive)
    if not (args.boot or batch):
        args.boot = True

    host = KernelHost()

    if args.boot:
        run_boot(host)
    else:
        host.boot()

    if args.ticks:
        host.spawn(1, args.ticks)
        run_ticks(host, args.ticks)

    if args.demo_ledger:
        run_demo_ledger(host)

    if args.script:
        run_script(host, args.script)
        return 0

    if batch:
        return 0

    while True:
        try:
            line = input("agora> ")
        except EOFError:
            print()
            break
        line = line.replace("\ufeff", "").strip()
        if not line:
            continue
        process_line(host, line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
