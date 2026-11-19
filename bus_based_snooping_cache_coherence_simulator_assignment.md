# Assignment: Bus-Based Snooping Cache Coherence Simulator

* **Course:** High Performance Computing
* **Topic:** Shared Memory Architecture & Snooping Protocols
* **Programming Languages Allowed:** Python 3, C++ (C++17 or later), or Java (SE 11 or later)

---

## 1. Overview & Objectives

In a bus-based symmetric multiprocessor (SMP) system, processors communicate with a shared global memory across a common bus. To alleviate bus contention, private local caches are placed between the processors and the bus. However, maintaining multiple copies of shared variables across local caches introduces the cache coherence problem.

Snooping protocols preserve coherence by having every local cache controller monitor ("snoop" on) bus activities and execute state transitions and data updates in response to memory access events.

In this assignment, you will design and implement an event-driven software simulator in Python, C++, or Java that models a bus-based shared-memory multiprocessor. Your program will parse initial variable states and timed processor memory operations, execute snooping coherence protocols, and generate formatted trace tables detailing state transitions and data flows across caches and global memory.

---

## 2. System Architecture & Constraints

Your simulator must model the following hardware components:

* **Processors:** 1 to 3 independent processing units ($P_1, P_2, P_3$ or $P, Q, R$).
* **Private Caches:** Each processor possesses a private local cache. Each cache tracks memory blocks by tag/variable name, stored data value, and current cache state.
* **Shared Bus:** A single broadcast communication medium connecting all caches and the main memory. Every bus transaction (read request, invalidation signal, write-back, or broadcast update) is visible to all connected caches simultaneously.
* **Global Memory:** A centralized shared memory storing between 1 and 3 variables (e.g., $X, Y, Z$).
* **Granularity:** One variable corresponds to one cache block.

---

## 3. Coherence Protocols to Implement

The simulator must support the core snooping protocols covered in the course curriculum:

### Protocol 1: Write-Invalidate and Write-Through
* **States:**
  * `VALID`: Cache copy is up to date and consistent with global memory.
  * `INV`: Cache copy is invalid or inconsistent.
* **Behavior:**
  * **Read-Hit:** Read directly from local cache.
  * **Read-Miss:** Fetch block from global memory; set state to `VALID`.
  * **Write-Hit:** Write value locally, broadcast an `INVALID` command on the bus to invalidate remote cache copies, and write through to update global memory.
  * **Write-Miss:** Fetch copy from global memory, broadcast an `INVALID` command, update global memory, update local cache, and set state to `VALID`.
  * **Block Replacement:** Because memory is continually updated via write-through, no write-back is required on eviction.

### Protocol 2: Write-Invalidate and Write-Back (Ownership Protocol)
* **States:**
  * `RO` (Shared / Read-Only): Valid data shared safely across one or more caches; memory is consistent.
  * `RW` (Exclusive / Read-Write): Exactly one valid cache copy exists (the owner); safe for local read and write operations; other cache copies are invalid.
  * `INV` (Invalid): Copy is invalid/stale.
* **Behavior:**
  * **Read-Hit:** Read locally; state remains unchanged.
  * **Read-Miss:** If no cache holds the block in `RW`, global memory supplies the block and the requesting cache enters `RO`. If an `RW` copy exists in another cache, that owner cache supplies the data, flushes/updates global memory, and both caches transition to `RO`.
  * **Write-Hit:** If already in `RW`, write locally without bus traffic. If currently `RO`, broadcast an `INVALID` command on the bus to invalidate other caches and transition to `RW`.
  * **Write-Miss:** Obtain block from memory (or owner cache if `RW`), broadcast `INVALID` to all caches, update value locally, and set state to `RW`.
  * **Block Replacement:** If the evicted block is in the `RW` state, it must be written back to main memory; blocks in `RO` or `INV` require no write-back.

### Protocol 3: Goodman's Write-Once Protocol
* **States:**
  * `VALID`: Block was fetched via read and is consistent with global memory.
  * `RES` (Reserved): Block has been written exactly once; global memory is consistent, and only this single cache holds a copy.
  * `DIRTY`: Block has been written more than once; memory is stale, and this cache owns the sole valid copy.
  * `INV`: Copy is invalid.
* **Behavior:**
  * **First Write (Write-Through):** A write-hit on a `VALID` block updates global memory, invalidates all other caches, and transitions to `RES`.
  * **Subsequent Writes (Write-Back):** Writing to a block in `RES` or `DIRTY` updates locally, issues no bus transaction, and sets state to `DIRTY`.
  * **Read-Miss Servicing:** If another cache holds the block in `DIRTY`, that cache supplies the data to the bus, updates main memory, and both caches transition to `VALID`.

*(Optional / Bonus Protocols: Write-Update Partial Write-Through and Write-Update Write-Back).*

---

## 4. Input Specifications

The program must accept inputs either through standard input (`stdin`) or via a formatted plain text file:

```text
# Line 1: Coherence Protocol selection
# Options: WRITE_INVALIDATE_WRITE_THROUGH | WRITE_INVALIDATE_WRITE_BACK | WRITE_ONCE
PROTOCOL: WRITE_INVALIDATE_WRITE_BACK

# Line 2: Initial values of 1, 2, or 3 variables in memory
MEMORY: X=5, Y=10, Z=20

# Line 3: Active processors
PROCESSORS: P1, P2, P3

# Line 4+: Sequential operations
# Format: <Processor_ID>: <Operation> (<Variable>[, <Value>])
# Allowed operations: Read (Var), Write (Var, Val), Replace (Var)
P1: Read (X)
P2: Read (X)
P2: Write (X, 10)
P2: Read (X)
P1: Read (Z)
P3: Write (X, 15)
P1: Write (X, 20)
P2: Read (X)
P1: Replace (X)
```

---

## 5. Required Program Outputs

The program must output two structured views: an operation trace table and a final summary report.

### 1. Step-by-Step Operation Trace Table
The trace output must match the structure found in lecture examples:

| Serial | Event | Memory ($X$) | Memory ($Y$) | Memory ($Z$) | $P_1$ Val ($X$) | $P_1$ State ($X$) | $P_2$ Val ($X$) | $P_2$ State ($X$) | $P_3$ Val ($X$) | $P_3$ State ($X$) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **0** | Initial State | 5 | 10 | 20 | | | | | | |
| **1** | P1 reads X (Read-Miss) | 5 | 10 | 20 | 5 | RO | | | | |
| **2** | P2 reads X (Read-Miss) | 5 | 10 | 20 | 5 | RO | 5 | RO | | |
| **3** | P2 updates X (W-Hit) | 5 | 10 | 20 | 5 | INV | 10 | RW | | |
| **4** | P2 reads X (Read-Hit) | 5 | 10 | 20 | 5 | INV | 10 | RW | | |

For each step, your trace generator must output:
1. **Serial Number** of the operation.
2. **Event Description** explicitly stating whether the access was a `Read-Hit`, `Read-Miss`, `Write-Hit`, `Write-Miss`, or `Replacement`.
3. **Current Values** in global memory for all tracked variables.
4. **Cache Contents and State** for each processor ($P_1, P_2, P_3$), reflecting value updates and state transitions (`VALID`, `INV`, `RO`, `RW`, `RES`, `DIRTY`).

### 2. Final System Summary Table & Statistics
Following the step-by-step trace, print a final state table and execution metrics:
* Final variable values across global memory and all caches.
* Total Read-Hits vs. Read-Misses.
* Total Write-Hits vs. Write-Misses.
* Number of Bus Invalidation Commands / Update Broadcasts.
* Number of Memory Write-Back Operations.

---

## 6. Verification Test Cases (Ground Truth Benchmarks)

Your simulator must match the analytical results documented in Chapter 4 of the textbook and lecture notes:

### Benchmark Test Case 1: Two Processors ($P$ and $Q$), Single Variable ($X$)
* **Initial State:** Memory $X = 5$
* **Operation Stream:**
  1. `P reads X` (Read-Miss)
  2. `Q reads X` (Read-Miss)
  3. `Q updates X=10` (Write-Hit)
  4. `Q reads X` (Read-Hit)
  5. `Q updates X=15` (Write-Hit)
  6. `P updates X=20` (Write-Miss)
  7. `Q reads X` (Read-Miss)
* **Validation Target:**
  * For Write-Invalidate Write-Through, trace output must match **Table 4.4**.
  * For Write-Invalidate Write-Back (Ownership), trace output must match **Table 4.6**.
  * For Goodman's Write-Once, trace output must match **Table 4.8**.

### Benchmark Test Case 2: Three Processors ($P_1, P_2, P_3$), Multiple Variables ($X, Z$)
* **Initial State:** Memory $X = 10$, $Z = 80$
* **Operation Stream:**
  1. `P1 reads X`
  2. `P2 reads X`
  3. `P3 reads X`
  4. `P1 updates X=35`
  5. `P1 reads Z`
  6. `P2 reads X`
  7. `P3 updates X=15`
  8. `P1 updates Z=81`
* **Validation Target:** Verify memory and cache states against **End-of-Chapter Problem 7**.

---

## 7. Suggested Class Architecture

To maintain modularity and clean separation of concerns, consider structuring your simulator around the following object-oriented model:

```text
CacheBlock
  - tag / variable_name
  - value
  - state (Enum: INV, VALID, RO, RW, RES, DIRTY, etc.)

Cache
  - processor_id
  - blocks (Map<String, CacheBlock>)
  - read(var_name) -> {Hit/Miss, Value}
  - write(var_name, value) -> {Hit/Miss}
  - snoop(bus_transaction) -> state_transition_actions

SharedBus
  - broadcast_read(var_name, requester_id)
  - broadcast_invalidate(var_name, sender_id)
  - broadcast_update(var_name, value, sender_id)
  - write_back_to_memory(var_name, value)

MainMemory
  - storage (Map<String, Integer>)

CoherenceSimulator (Engine)
  - load_input(file_or_stdin)
  - step() / run_all()
  - print_trace_table()
```

---

## 8. Deliverables & Grading Rubric

### Deliverables
1. **Source Code:** Complete, well-documented source files in Python, C++, or Java.
2. **README:** Compilation/run instructions and CLI options (e.g., `python simulator.py input.txt` or `java Simulator input.txt`).
3. **Verification Report (PDF):** Traces of Benchmark Test Cases 1 & 2 demonstrating agreement with Tables 4.4, 4.6, and 4.8.

### Evaluation Breakdown
* **Protocol Accuracy (45%):**
  * Write-Invalidate Write-Through implementation (15%).
  * Write-Invalidate Write-Back/Ownership implementation (15%).
  * Goodman's Write-Once implementation (15%).
* **Trace & Output Formatting (25%):** Correct identification of Read/Write Hits and Misses, accurate tracking of cache and memory values, and aligned trace table output.
* **Configurability & Edge Cases (15%):** Dynamically supports 1 to 3 variables, 1 to 3 processors, and arbitrary access streams.
* **Code Design & Documentation (15%):** Clean separation of Cache, Bus, Memory, and Controller logic with helpful comments.