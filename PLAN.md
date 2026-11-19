 # Implementation Plan

## 1. Requirements and Repository Baseline
- Parse the assignment and implement the three required protocols plus both bonus variants:
  - `WRITE_INVALIDATE_WRITE_THROUGH`
  - `WRITE_INVALIDATE_WRITE_BACK`
  - `WRITE_ONCE`
  - `WRITE_UPDATE_PARTIAL_WRITE_THROUGH`
  - `WRITE_UPDATE_WRITE_BACK`
- Support stdin and plain-text input files, 1--3 processors, 1--3 variables, reads, writes, and replacements.
- Preserve the same trace format and output tables for every protocol.

## 2. Core Python Model
- Create an object-oriented event engine with `CacheBlock`, `Cache`, `MainMemory`, `SharedBus`, and `CoherenceSimulator`.
- Use protocol-independent operation parsing and statistics collection.
- Represent protocol-specific cache states and expose them in a single trace snapshot.
- Add input validation with clear line and field diagnostics.

## 3. Protocol Engines
- Implement write-invalidate/write-through:
  - cache-local reads and writes,
  - invalidation broadcasts,
  - immediate global-memory writes.
- Implement write-invalidate/write-back:
  - `RO`, `RW`, and `INV`,
  - owner flushes,
  - read servicing and replacement write-backs.
- Implement Goodman's write-once:
  - `VALID`, `RES`, `DIRTY`, and `INV`,
  - first write write-through, later write-backs, and dirty read servicing.
- Implement bonus write-update partial write-through:
  - valid local copies receive writes by broadcast update,
  - uncached copies are fetched but not implicitly shared,
  - memory is always updated, and other valid copies remain valid.
- Implement bonus write-update write-back:
  - shared `VALID` copies receive broadcast updates,
  - memory is updated on write,
  - owned/dirty copies write back on read or replacement,
  - track update broadcasts separately from invalidation commands.

## 4. CLI and Trace Output
- Add `simulator.py` as the runnable entry point.
- Support `python simulator.py [input.txt]`; default to stdin.
- Print the numbered initial-state row and every operation row.
- Dynamically create memory and processor/cache columns for the configured variables and processors.
- Print final memory/cache tables plus hit/miss, invalidation/update, and write-back metrics.
- Print help and protocol/input validation errors on stderr.

## 5. Tests
- Add focused unit tests for parser, cache, memory, bus, replacements, and each protocol.
- Add benchmark fixtures for the assignment's two processor/single-variable and three processor/multiple-variable streams.
- Include analytical assertions for the final benchmark states and statistics.

## 6. LaTeX Verification Report
- Create `report/report.tex` and supporting assets as needed.
- Document protocol definitions, architecture, test methodology, benchmark traces, and final results.
- Generate `report/report.pdf` for deliverable submission if a LaTeX installation is available.
- Add tables for required benchmark Test Cases 1 and 2 and for bonus protocol results.

## 7. Documentation and Release Verification
- Add `README.md` with requirements, syntax, examples, CLI usage, protocol names, test commands, and LaTeX build instructions.
- Run the complete test suite and the benchmark commands.
- Inspect diffs and repository status.
- Commit and push each major completed milestone to `origin/main`.