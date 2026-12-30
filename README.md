# PneumaOS

NafsLogos is a deterministic, freestanding systems language. PneumaOS is the small kernel and simulator that runs it.

The project has no third-party dependencies. It needs only Python 3.10 or newer.

---

## Overview

NafsLogos treats a program as a bounded psychic economy. Three frames share one runtime:

| Frame | Arithmetic | Enforced rule |
|---|---|---|
| `id` | Modular word arithmetic | Values wrap at 64 bits |
| `ego` | Signed arithmetic | Ordinary evaluation |
| `superego` | Exact arithmetic | Division must be exact; budgets must hold |

Every value carries an **ontology** that states what kind of thing it is. `pathos` is the only mutable ontology. `ananke` is never mutable. Money moves through **double-entry ledgers**, so a program cannot end while a ledger is unbalanced or while allocations are live.

Faults are named after the failure they represent. A `khatar` block can catch one, restructure it, or re-raise it.

## Language at a glance

```nafs
marhabam ana nura kaiva halok [ousia: mudir]
sir ego
kan shahada pathos int = 3
qal "ahlan"
qal shahada
sir id
kan ruh khaos int = khaos 41
qal ruh + 1
sir superego
qal shahada * 2
telos arbah shahada + 2
nihaya
```

Run it:

```powershell
cd NafsLogos
python -m compiler run examples\hello_ritual.nafs
```

Output:

```text
ritual nura ousia=mudir
frame ego
state shahada=3
qal ahlan
qal 3
frame id
state ruh=41
qal 42
frame superego
qal 6
arbah 5
nihaya clean
```

### Statements

| Statement | Purpose |
|---|---|
| `kan` / `khazina` | Declare a value; `khazina` marks a heap-backed one |
| `istithmar` / `tasfiya` | Debit or credit a ledger |
| `raasmal` | Set a budget ceiling |
| `muqawala` / `mashru` | Declare a contract or a company |
| `iza_kan` / `ilda_kan` | Branch |
| `ma_dama` | Loop |
| `khatar` | Catch a fault |
| `nomos` | Static law; a false law stops the build |
| `theoria` | Record a trace event |
| `dialogos` | Read one line of input |
| `katharsis` | Clear a ledger |
| `syllogismos` | Multi-way case analysis with `kategoria` and `heteron` |
| `qal` | Print |
| `telos arbah` | Return a value |

### Default faults

`iflas`, `khasara`, `inqisam`, `aporia`.

### Compiler pipeline

Lexical normalization → recursive-descent parsing → semantic analysis → hypergraph construction → bytecode compilation → execution, or C99 / x86_64 NASM generation.

## Repository layout

```text
NafsLogos/
  compiler/     lexer, parser, sema, bytecode, VM, hypergraph, C and ASM codegen, CLI
  examples/     seven runnable programs
  tests/        80 unit tests
  build/        generated C and ASM for each example
  SPEC.md       language reference; the examples are checked against it

System/
  kernel/       NafsLogos kernel modules: panic, memory, scheduler, fs, shell, boot
  os/           freestanding boot path: NASM stub, generated C, VGA, linker script
  simulator/    kernel host and interactive shell
  tests/        21 unit tests
```

## Command line

Run all commands from `NafsLogos`.

| Command | Result |
|---|---|
| `python -m compiler lex <file>` | Tokens with line, column and frame hint |
| `python -m compiler check <file>` | Frames, contracts, ledgers, budgets, opcodes, cycles, leaks |
| `python -m compiler run <file>` | Execute on the VM |
| `python -m compiler run <file> --stdin <file>` | Feed input to `dialogos` |
| `python -m compiler graph <file>` | Dump the semantic hypergraph |
| `python -m compiler disasm <file>` | Dump bytecode |
| `python -m compiler build-c <file> -o <out.c>` | Generate freestanding C99 |
| `python -m compiler build-asm <file> -o <out.asm>` | Generate x86_64 NASM |
| `python -m compiler spec-check` | Check `SPEC.md` against all seven examples |

`check` reports the static picture before anything runs. Zero cycles, zero unreachable nodes and zero leaks mean the program is structurally sound.

## Kernel simulator

The simulator boots the kernel modules in order, then gives an `agora>` shell.

```powershell
cd System
python simulator\pneuma_sim.py --boot
```

Inside the shell:

```text
write note hello
cat note
sir superego
qal 7 / 2
exit
```

The second line prints `hello`. The fourth prints a fault, because `superego` refuses inexact division. Frame and variable state persist between lines.

Other modes:

| Command | Result |
|---|---|
| `python simulator\pneuma_sim.py --ticks 3` | Run the scheduler for three ticks |
| `python simulator\pneuma_sim.py --demo-ledger` | Allocate and free pages, printing the ledger |
| `python simulator\pneuma_sim.py --script <file>` | Run a list of shell lines |

## Freestanding build

The boot path compiles the kernel to bare metal. It needs `python`, `nasm`, `gcc` (with 32-bit code generation) and `ld` on `PATH`. All objects and the boot stub are linked as 32-bit ELF images.

```powershell
cd System\os
.\build.ps1          # writes build\pneumaos.elf
.\run_qemu.ps1       # boots it in QEMU
```

`run_qemu.ps1` needs `qemu-system-x86_64`. The build writes the generated C for `System\os\boot.nafs` to `System\os\build\boot_c.c`; the assembly stub is `System\os\boot.asm`.

## Tests

```powershell
cd NafsLogos
python -m unittest discover -s tests
python -m compiler spec-check

cd ..\System
python -m unittest discover -s tests
```

Expected: 80 tests pass, `spec ok` with `examples 7`, then 21 tests pass.

## Specifications

`NafsLogos\SPEC.md` defines the lexical rules, the full grammar, the operator matrix, ledger invariants, the fault taxonomy and every example with its expected output. `spec-check` compiles each example and compares the result to the text in the file, so the reference cannot drift from the implementation.

## Status

Language and kernel run on the bytecode VM and in the simulator. The generated C backend matches the VM trace and exit status for every example, and the compiler tests validate both the C and NASM output. The freestanding image has not been built or booted yet; it requires `nasm` and `qemu-system-x86_64` on `PATH`.

---

## License

MIT — see [LICENSE](LICENSE).
