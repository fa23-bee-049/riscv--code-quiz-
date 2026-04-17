# RISC-V Instruction Set Explorer

Python solution for the mentorship challenge with all required tiers:

1. Parse `instr_dict.json` and group instructions by extension tag.
2. Cross-reference extension coverage against `riscv-isa-manual` AsciiDoc sources.
3. Generate a shared-instruction extension graph (text + DOT), plus unit tests.

## Requirements

- Python 3.9+
- Internet access (if you use default remote sources)

No third-party dependencies are required.

## Run

From this folder:

```bash
python riscv_instruction_set_explorer.py
```

This will:

- Fetch `instr_dict.json` from `rpsene/riscv-extensions-landscape`
- Fetch `src/*.adoc` from `riscv/riscv-isa-manual`
- Print Tier 1 and Tier 2 reports
- Write graph artifacts to `output/`

## Use local copies (optional)

```bash
python riscv_instruction_set_explorer.py ^
  --instr-source path\to\instr_dict.json ^
  --manual-source path\to\riscv-isa-manual
```

If `--manual-source` points to the repo root, the program scans `<manual-source>\src\**\*.adoc`.

## Run tests

```bash
python -m unittest discover -s tests -p "test_*.py"
```

## Graph outputs

After running, these are generated:

- `output/shared_extension_graph.txt`
- `output/shared_extension_graph.dot`

DOT file can be rendered with Graphviz:

```bash
dot -Tpng output\shared_extension_graph.dot -o output\shared_extension_graph.png
```

## Sample output (excerpt)

```text
== Tier 1: Extension Summary ==
rv_zba | 4 instructions | e.g. SH1ADD
...

== Tier 2: ISA Manual Cross-Reference ==
42 matched, 3 in JSON only, 5 in manual only
...
```

## Notes / assumptions

- Extension normalization maps tags like `rv_zba` and `rv64_zba` to canonical `Zba` for cross-reference.
- Composite tags (for example `rv_zabha_zacas`) are split into component extensions (`Zabha`, `Zacas`) when comparing against ISA manual mentions.
- Tier 1 reporting keeps raw tag names exactly as provided by `instr_dict.json`.
