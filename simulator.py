#!/usr/bin/env python3
"""Bus-based snooping cache-coherence simulator."""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, TextIO


PROTOCOLS = {
    "WRITE_INVALIDATE_WRITE_THROUGH",
    "WRITE_INVALIDATE_WRITE_BACK",
    "WRITE_ONCE",
    "WRITE_UPDATE_PARTIAL_WRITE_THROUGH",
    "WRITE_UPDATE_WRITE_BACK",
}


@dataclass
class CacheBlock:
    value: int
    state: str


@dataclass
class Cache:
    processor_id: str
    blocks: Dict[str, CacheBlock] = field(default_factory=dict)

    def has(self, variable: str) -> bool:
        block = self.blocks.get(variable)
        return block is not None and block.state != "INV"

    def block(self, variable: str) -> Optional[CacheBlock]:
        block = self.blocks.get(variable)
        if block is not None and block.state != "INV":
            return block
        return None

    def set(self, variable: str, value: int, state: str) -> None:
        self.blocks[variable] = CacheBlock(value, state)

    def invalidate(self, variable: str) -> None:
        block = self.blocks.get(variable)
        if block is not None:
            block.state = "INV"

    def replace(self, variable: str) -> None:
        self.blocks.pop(variable, None)


class MainMemory:
    def __init__(self, values: Dict[str, int]) -> None:
        self.values = dict(values)

    def read(self, variable: str) -> int:
        return self.values[variable]

    def write(self, variable: str, value: int) -> None:
        self.values[variable] = value


@dataclass(frozen=True)
class Operation:
    processor: str
    kind: str
    variable: str
    value: Optional[int] = None


@dataclass
class Config:
    protocol: str
    memory: Dict[str, int]
    processors: List[str]
    operations: List[Operation]


@dataclass
class Statistics:
    read_hits: int = 0
    read_misses: int = 0
    write_hits: int = 0
    write_misses: int = 0
    invalidations: int = 0
    update_broadcasts: int = 0
    writebacks: int = 0


class SharedBus:
    def __init__(self, memory: MainMemory, caches: Dict[str, Cache]) -> None:
        self.memory = memory
        self.caches = caches
        self.stats = Statistics()

    def invalidate(self, variable: str, sender: str) -> None:
        self.stats.invalidations += 1
        for processor, cache in self.caches.items():
            if processor != sender:
                cache.invalidate(variable)

    def update(self, variable: str, value: int, sender: str) -> None:
        self.stats.update_broadcasts += 1
        for processor, cache in self.caches.items():
            if processor != sender:
                block = cache.block(variable)
                if block is not None:
                    block.value = value


def parse_config(text: str) -> Config:
    protocol: Optional[str] = None
    memory: Optional[Dict[str, int]] = None
    processors: Optional[List[str]] = None
    operations: List[Operation] = []

    for line_number, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            raise ValueError("Line {}: expected KEY: VALUE".format(line_number))
        key, value = (part.strip() for part in line.split(":", 1))

        if key == "PROTOCOL":
            protocol = value.upper()
            if protocol not in PROTOCOLS:
                raise ValueError(
                    "Line {}: unknown protocol {!r}; choose {}".format(
                        line_number, value, ", ".join(sorted(PROTOCOLS))
                    )
                )
        elif key == "MEMORY":
            memory = {}
            if not value:
                raise ValueError("Line {}: MEMORY cannot be empty".format(line_number))
            for item in value.split(","):
                match = re.fullmatch(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(-?\d+)\s*", item)
                if not match:
                    raise ValueError("Line {}: invalid memory item {!r}".format(line_number, item))
                variable, initial_value = match.groups()
                variable = variable.upper()
                if variable in memory:
                    raise ValueError("Line {}: duplicate variable {}".format(line_number, variable))
                memory[variable] = int(initial_value)
            if not 1 <= len(memory) <= 3:
                raise ValueError("Line {}: MEMORY must contain 1 to 3 variables".format(line_number))
        elif key == "PROCESSORS":
            processors = [item.strip().upper() for item in value.split(",") if item.strip()]
            if not 1 <= len(processors) <= 3:
                raise ValueError("Line {}: PROCESSORS must contain 1 to 3 processors".format(line_number))
            if len(set(processors)) != len(processors):
                raise ValueError("Line {}: duplicate processor ID".format(line_number))
        else:
            processor = key.upper()
            match = re.fullmatch(
                r"(Read|Write|Replace)\s*\(([^)]*)\)",
                value,
                flags=re.IGNORECASE,
            )
            if not match:
                raise ValueError("Line {}: invalid operation {!r}".format(line_number, value))
            kind = match.group(1).capitalize()
            arguments = [item.strip() for item in match.group(2).split(",")]
            if kind == "Read":
                if len(arguments) != 1:
                    raise ValueError("Line {}: Read requires one variable".format(line_number))
                operations.append(Operation(processor, "Read", arguments[0].upper()))
            elif kind == "Write":
                if len(arguments) != 2:
                    raise ValueError("Line {}: Write requires a variable and value".format(line_number))
                try:
                    operation_value = int(arguments[1])
                except ValueError:
                    raise ValueError("Line {}: write value must be an integer".format(line_number))
                operations.append(Operation(processor, "Write", arguments[0].upper(), operation_value))
            else:
                if len(arguments) != 1:
                    raise ValueError("Line {}: Replace requires one variable".format(line_number))
                operations.append(Operation(processor, "Replace", arguments[0].upper()))

    if protocol is None:
        raise ValueError("Missing PROTOCOL declaration")
    if memory is None:
        raise ValueError("Missing MEMORY declaration")
    if processors is None:
        raise ValueError("Missing PROCESSORS declaration")

    operation_processors = {operation.processor for operation in operations}
    unknown_processors = operation_processors - set(processors)
    if unknown_processors:
        raise ValueError("Operations use inactive processor(s): {}".format(", ".join(sorted(unknown_processors))))
    unknown_variables = {
        operation.variable
        for operation in operations
        if operation.variable not in memory
    }
    if unknown_variables:
        raise ValueError("Operations use undeclared variable(s): {}".format(", ".join(sorted(unknown_variables))))
    return Config(protocol, memory, processors, operations)


class CoherenceSimulator:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.protocol = config.protocol
        self.memory = MainMemory(config.memory)
        self.caches = {processor: Cache(processor) for processor in config.processors}
        self.bus = SharedBus(self.memory, self.caches)
        self.trace: List[Dict[str, object]] = []

    def snapshot(self) -> Dict[str, object]:
        return {
            "memory": dict(self.memory.values),
            "caches": {
                processor: {
                    variable: (block.value, block.state)
                    for variable, block in cache.blocks.items()
                }
                for processor, cache in self.caches.items()
            },
        }

    def initial_snapshot(self) -> None:
        self.trace.append({"serial": 0, "event": "Initial State", **self.snapshot()})

    def run(self) -> List[Dict[str, object]]:
        self.initial_snapshot()
        for operation in self.config.operations:
            if operation.kind == "Read":
                event = self._read(operation.processor, operation.variable)
            elif operation.kind == "Write":
                event = self._write(operation.processor, operation.variable, operation.value)
            else:
                event = self._replace(operation.processor, operation.variable)
            self.trace.append({"serial": len(self.trace), "event": event, **self.snapshot()})
        return self.trace

    def _owners(self, variable: str, state: Optional[str] = None) -> List[str]:
        owners = []
        for processor, cache in self.caches.items():
            block = cache.block(variable)
            if block is not None and (state is None or block.state == state):
                owners.append(processor)
        return owners

    def _read(self, processor: str, variable: str) -> str:
        cache = self.caches[processor]
        block = cache.block(variable)
        if block is not None:
            self.bus.stats.read_hits += 1
            if self.protocol == "WRITE_ONCE" and block.state == "DIRTY":
                pass
            return "{} reads {} (Read-Hit)".format(processor, variable)

        self.bus.stats.read_misses += 1

        if self.protocol == "WRITE_INVALIDATE_WRITE_THROUGH":
            cache.set(variable, self.memory.read(variable), "VALID")
        elif self.protocol == "WRITE_INVALIDATE_WRITE_BACK":
            rw_owners = self._owners(variable, "RW")
            if rw_owners:
                owner = rw_owners[0]
                owner_block = self.caches[owner].block(variable)
                assert owner_block is not None
                value = owner_block.value
                self.memory.write(variable, value)
                self.bus.stats.writebacks += 1
                for other in rw_owners:
                    self.caches[other].set(variable, value, "RO")
                cache.set(variable, value, "RO")
            else:
                cache.set(variable, self.memory.read(variable), "RO")
        elif self.protocol == "WRITE_ONCE":
            dirty_owners = self._owners(variable, "DIRTY")
            if dirty_owners:
                owner = dirty_owners[0]
                owner_block = self.caches[owner].block(variable)
                assert owner_block is not None
                value = owner_block.value
                self.memory.write(variable, value)
                self.bus.stats.writebacks += 1
                self.caches[owner].set(variable, value, "VALID")
                cache.set(variable, value, "VALID")
            else:
                reserved_owners = self._owners(variable, "RES")
                if reserved_owners:
                    owner = reserved_owners[0]
                    owner_block = self.caches[owner].block(variable)
                    assert owner_block is not None
                    value = owner_block.value
                    self.caches[owner].set(variable, value, "VALID")
                    cache.set(variable, value, "VALID")
                else:
                    cache.set(variable, self.memory.read(variable), "VALID")
        elif self.protocol == "WRITE_UPDATE_PARTIAL_WRITE_THROUGH":
            cache.set(variable, self.memory.read(variable), "VALID")
        elif self.protocol == "WRITE_UPDATE_WRITE_BACK":
            dirty_owners = self._owners(variable, "DIRTY")
            if dirty_owners:
                owner = dirty_owners[0]
                owner_block = self.caches[owner].block(variable)
                assert owner_block is not None
                value = owner_block.value
                self.memory.write(variable, value)
                self.bus.stats.writebacks += 1
                self.caches[owner].set(variable, value, "VALID")
                cache.set(variable, value, "VALID")
            else:
                cache.set(variable, self.memory.read(variable), "VALID")
        return "{} reads {} (Read-Miss)".format(processor, variable)

    def _write(self, processor: str, variable: str, value: Optional[int]) -> str:
        assert value is not None
        cache = self.caches[processor]
        block = cache.block(variable)
        hit = block is not None
        if hit:
            self.bus.stats.write_hits += 1
        else:
            self.bus.stats.write_misses += 1

        if self.protocol == "WRITE_INVALIDATE_WRITE_THROUGH":
            cache.set(variable, value, "VALID")
            self.bus.invalidate(variable, processor)
            self.memory.write(variable, value)
        elif self.protocol == "WRITE_INVALIDATE_WRITE_BACK":
            if hit and block is not None and block.state == "RW":
                block.value = value
            elif hit and block is not None and block.state == "RO":
                cache.set(variable, value, "RW")
                self.bus.invalidate(variable, processor)
            else:
                rw_owners = self._owners(variable, "RW")
                if rw_owners:
                    owner = rw_owners[0]
                    owner_block = self.caches[owner].block(variable)
                    assert owner_block is not None
                    self.memory.write(variable, owner_block.value)
                    self.bus.stats.writebacks += 1
                    self.caches[owner].invalidate(variable)
                else:
                    cache.set(variable, self.memory.read(variable), "INV")
                    cache.invalidate(variable)
                cache.set(variable, value, "RW")
                self.bus.invalidate(variable, processor)
        elif self.protocol == "WRITE_ONCE":
            if hit and block is not None and block.state == "VALID":
                block.value = value
                block.state = "RES"
                self.bus.invalidate(variable, processor)
                self.memory.write(variable, value)
            elif hit and block is not None and block.state in ("RES", "DIRTY"):
                block.value = value
                block.state = "DIRTY"
            else:
                cache.set(variable, value, "RES")
                self.bus.invalidate(variable, processor)
                self.memory.write(variable, value)
        elif self.protocol == "WRITE_UPDATE_PARTIAL_WRITE_THROUGH":
            if not hit:
                cache.set(variable, value, "VALID")
            else:
                block.value = value
            self.bus.update(variable, value, processor)
            self.memory.write(variable, value)
        elif self.protocol == "WRITE_UPDATE_WRITE_BACK":
            if hit and block is not None and block.state == "DIRTY":
                block.value = value
            else:
                cache.set(variable, value, "DIRTY")
                for other_processor, other_cache in self.caches.items():
                    if other_processor != processor:
                        other_block = other_cache.block(variable)
                        if other_block is not None:
                            other_block.value = value
                            other_block.state = "VALID"
                self.bus.stats.update_broadcasts += 1
        qualifier = "Write-Hit" if hit else "Write-Miss"
        return "{} updates {}={} ({})".format(processor, variable, value, qualifier)

    def _replace(self, processor: str, variable: str) -> str:
        cache = self.caches[processor]
        block = cache.block(variable)
        if block is not None:
            if self.protocol == "WRITE_INVALIDATE_WRITE_BACK" and block.state == "RW":
                self.memory.write(variable, block.value)
                self.bus.stats.writebacks += 1
            elif self.protocol == "WRITE_ONCE" and block.state == "DIRTY":
                self.memory.write(variable, block.value)
                self.bus.stats.writebacks += 1
            elif self.protocol == "WRITE_UPDATE_WRITE_BACK" and block.state == "DIRTY":
                self.memory.write(variable, block.value)
                self.bus.stats.writebacks += 1
        cache.replace(variable)
        return "{} replaces {} (Replacement)".format(processor, variable)


def format_trace(config: Config, trace: List[Dict[str, object]]) -> str:
    headers = ["Serial", "Event"]
    for variable in sorted(config.memory):
        headers.append("Memory (${}$)".format(variable))
    for processor in config.processors:
        for variable in sorted(config.memory):
            headers.append("${}$ Val (${}$)".format(processor, variable))
            headers.append("${}$ State (${}$)".format(processor, variable))

    widths = [len(header) for header in headers]
    rows: List[List[str]] = []
    for row in trace:
        cells = [str(row["serial"]), str(row["event"])]
        memory = row["memory"]
        assert isinstance(memory, dict)
        for variable in sorted(config.memory):
            cells.append(str(memory[variable]))
        caches = row["caches"]
        assert isinstance(caches, dict)
        for processor in config.processors:
            for variable in sorted(config.memory):
                cache_entry = caches[processor].get(variable)
                if cache_entry is None:
                    cells.extend(["", ""])
                else:
                    value, state = cache_entry
                    cells.extend([str(value), state])
        rows.append(cells)
        for index, cell in enumerate(cells):
            widths[index] = max(widths[index], len(cell))

    lines = [row_format(headers, widths), row_format(["-" * width for width in widths], widths)]
    for row in rows:
        lines.append(row_format(row, widths))
    return "\n".join(lines)


def row_format(cells: Sequence[str], widths: Sequence[int]) -> str:
    return "| " + " | ".join("{:<{}}".format(cell, width) for cell, width in zip(cells, widths)) + " |"


def format_final(config: Config, simulator: CoherenceSimulator) -> str:
    snapshot = simulator.snapshot()
    final_memory = snapshot["memory"]
    final_caches = snapshot["caches"]
    assert isinstance(final_memory, dict)
    assert isinstance(final_caches, dict)

    headers = ["Processor/Memory"]
    for variable in sorted(config.memory):
        headers.append("{}".format(variable))
    rows: List[List[str]] = [["Global Memory"] + [str(final_memory[variable]) for variable in sorted(config.memory)]]
    for processor in config.processors:
        row = [processor]
        for variable in sorted(config.memory):
            cache_entry = final_caches[processor].get(variable)
            row.append("" if cache_entry is None else "{} ({})".format(cache_entry[0], cache_entry[1]))
        rows.append(row)

    widths = [len(header) for header in headers]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))
    lines = ["\nFinal State", row_format(headers, widths), row_format(["-" * width for width in widths], widths)]
    for row in rows:
        lines.append(row_format(row, widths))

    stats = simulator.bus.stats
    lines.extend([
        "\nExecution Metrics",
        "Read-Hits: {}".format(stats.read_hits),
        "Read-Misses: {}".format(stats.read_misses),
        "Write-Hits: {}".format(stats.write_hits),
        "Write-Misses: {}".format(stats.write_misses),
        "Bus Invalidation Commands: {}".format(stats.invalidations),
        "Update Broadcasts: {}".format(stats.update_broadcasts),
        "Memory Write-Back Operations: {}".format(stats.writebacks),
    ])
    return "\n".join(lines)


def main(argv: Iterable[str] = sys.argv[1:]) -> int:
    arguments = list(argv)
    if "-h" in arguments or "--help" in arguments:
        print("Usage: python simulator.py [input.txt]")
        print("If no file is provided, the configuration is read from stdin.")
        print("Protocols: " + ", ".join(sorted(PROTOCOLS)))
        return 0
    if len(arguments) > 1:
        print("Usage: python simulator.py [input.txt]", file=sys.stderr)
        return 2

    try:
        if arguments:
            with open(arguments[0], "r", encoding="utf-8") as input_file:
                text = input_file.read()
        else:
            text = sys.stdin.read()
        config = parse_config(text)
        simulator = CoherenceSimulator(config)
        trace = simulator.run()
        print("Operation Trace")
        print(format_trace(config, trace))
        print(format_final(config, simulator))
        return 0
    except (OSError, ValueError) as error:
        print("Error: {}".format(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
