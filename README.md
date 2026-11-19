# Bus-Based Snooping Cache Coherence Simulator

A Python 3 event simulator for a 1--3 processor SMP with a single shared bus and 1--3 global-memory variables.

## Requirements

- Python 3.9 or later
- Optional: a LaTeX distribution for building `report/report.pdf`

## Run

Read a configuration from a file:

```text
python simulator.py sample_input.txt
```

Or read from standard input:

```text
python simulator.py < sample_input.txt
```

## Input Format

```text
PROTOCOL: WRITE_INVALIDATE_WRITE_BACK
MEMORY: X=5, Y=10, Z=20
PROCESSORS: P1, P2, P3
P1: Read (X)
P2: Read (X)
P2: Write (X, 10)
P1: Replace (X)
```

Supported protocols:

- `WRITE_INVALIDATE_WRITE_THROUGH`
- `WRITE_INVALIDATE_WRITE_BACK`
- `WRITE_ONCE`
- `WRITE_UPDATE_PARTIAL_WRITE_THROUGH`
- `WRITE_UPDATE_WRITE_BACK`

For the bonus write-update/write-back protocol, this implementation uses `VALID`, `DIRTY`, and `INV` states. Valid shared copies receive broadcast updates; a dirty cache flushes on replacement or dirty-owner read service.

## Tests

```text
python -m unittest discover -s tests -v
```

The supplied benchmark fixtures are in `benchmarks/`:

```text
python simulator.py benchmarks/test_case1_write_through.txt
python simulator.py benchmarks/test_case1_ownership.txt
python simulator.py benchmarks/test_case1_write_once.txt
python simulator.py benchmarks/test_case2.txt
python simulator.py benchmarks/bonus_partial_write_through.txt
python simulator.py benchmarks/bonus_write_back.txt
```

## LaTeX Report

```text
cd report
latexmk -pdf -interaction=nonstopmode report.tex
```

If `latexmk` is unavailable, use MiKTeX or TeX Live directly:

```text
pdflatex -interaction=nonstopmode report.tex
pdflatex -interaction=nonstopmode report.tex
```

Run both passes so the table of contents and cross-references are resolved.
