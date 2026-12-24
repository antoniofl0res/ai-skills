---
name: graph-mapping
description: 'Decompose complex multi-step, branching, or parallel workflows into explicit directed graphs (DAGs) with typed nodes, conditional routing predicates, parallel fan-outs, and verified artifact edge contracts. Use whenever the user asks to map a workflow as a graph, design an agentic pipeline or DAG, turn a protocol into executable stages, convert a linear process into nodes and edges, or run a staged workflow with strict handoff verification. Do NOT use for unstructured iterative loops without a known topology (use loop-engineering), pre-action safety gating alone (use preflight), post-execution defect auditing (use stress-test), or session-to-session wrap-up briefs (use handoff).'
---
# Graph Mapping

Design and execute multi-step agent workflows as explicit directed graphs with typed nodes and verified edge contracts. Separating workflow topology (nodes, branches, and handoff schemas) from runtime execution prevents silent state loss, unverified prose handoffs, and hallucinated downstream synthesis.

## When to Use

Trigger when the user asks to:

- Map, architect, or visualize a recurring workflow, protocol, or pipeline as a directed graph or DAG.
- Break a complex task into staged nodes with parallel fan-outs, join points, conditional routing, or human-in-the-loop gates.
- Execute a multi-stage workflow step by step where downstream stages depend strictly on upstream artifacts.
- Audit an existing workflow specification for missing handoff contracts, unguarded cycles, or orphan steps.

Do NOT trigger for:

- Unstructured iterative debugging, refactoring, or exploration with unknown topology (use `loop-engineering`).
- Single-step pre-action risk checks (use `preflight`).
- Post-execution adversarial verification of finished outputs (use `stress-test`).
- Cold-start session transfer summaries (use `handoff`).
- Linear 1 to 3 step tasks where graph overhead adds no clarity.

## Node Taxonomy

Assign every step exactly one primary node type so responsibilities stay atomic and verifiable:

- `Gate`: Locks scope/parameters, checks preconditions, or blocks execution until approval.
- `Fan-out`: Runs 2+ independent read, search, or compute branches in parallel.
- `Transform`: Deterministically joins, deduplicates, filters, or normalizes branch outputs. Declare a join policy for every `Fan-out -> Transform` boundary: **fail-fast** (halt until fixed) when a required branch fails or times out; **proceed-with-degraded-flag** (continue and record the missing branch explicitly in the output artifact and summary) only for optional or unavailable branches.
- `Route`: Classifies records or state using explicit boolean predicates; sends uncertain cases to a fallback or human-review edge.
- `Extract`: Pulls structured records, runs calculations, or executes scripts against verified inputs.
- `Emit`: Aggregates finalized data into user-facing outputs (reports, tables, visuals) and surfaces durable artifacts.

## Steps

### 1. Choose the Operating Mode

- **Blueprint mode** (designing or documenting): Output the graph specification without executing tool-heavy stages.
- **Execution mode** (running the graph): Advance stage by stage, persisting real outputs and passing edge checks before entering the next node.

### 2. Define the Entry Gate

State the entry contract before drawing downstream nodes:

- `Trigger`: What starts the graph.
- `Locked parameters`: Fixed scope, constraints, mode flags, and excluded domains.
- `Durable state root`: Declare both the **intra-session path** (sandbox/VM workspace directory for in-run chaining) and, for workflows spanning turns, compaction, or different runtime surfaces, a **cross-turn persistent store** (Drive folder, Git repository, or surfaced downloadable file chips). Never assume local VM paths survive runtime handoffs or carry counts forward without reading back the file.

### 3. Map Nodes and Typed Edge Contracts

For every transition between nodes, define an explicit edge contract. Prose summaries from earlier turns are not valid state contracts for critical downstream nodes.

Each edge must specify:

- `From -> To`: Source and target node IDs.
- `Artifact`: Exact filename, structured object, or persistent record ID carried across the edge.
- `Schema / invariants`: Required columns, keys, or count-balance rules (for example, `input_count == included + excluded + flagged`).
- `Validation check`: A runnable or directly inspectable check (file exists, non-empty, header/row match, schema valid).
- `Fallback`: Exact behavior when the check fails (halt and escalate, route to human review, or re-run upstream node).

### 4. Bound Any Cycles

Prefer an acyclic graph (DAG). When a feedback edge is genuinely required (for example, critique-revise, retry, or tipping-point bisection):

- Label the edge explicitly as a cycle.
- Attach a countable cap (`max_iters`) and a deterministic exit predicate.
- Delegate runtime control inside that cyclic node to `loop-engineering` (stall detection, checkpointing, and failure routing).

### 5. Present the Graph Specification

In Blueprint mode, produce a concise, scannable specification containing:

1. **Node table**: ID, Node type, Responsibility, Tools or inputs, Exit state.
2. **Edge contract table**: From -> To, Artifact, Schema / invariants, Validation check, Fallback.
3. **Topology diagram**: A compact Mermaid flowchart (quoting any node labels containing parentheses, brackets, or colons).
4. **Pending assumptions or unresolved gaps**: Flag any external/manual branches or missing credentials explicitly.

### 6. Enforce Edge Verification During Execution

In Execution mode, treat every edge check as a hard gate:

- Write the node's output artifact to the durable state root before declaring the node complete.
- Read back and verify the incoming artifact directly at the start of the next node using this minimum verification triplet, grounded in actual tool output: (1) **exists and non-empty**, (2) **header/schema and row count readout**, and (3) **count-balance assertion** against the upstream edge invariant. Never display counts or rely on prior assistant summary prose without live readout from the underlying file or dataset.
- If an incoming artifact is missing, corrupted, or fails count-balance checks, stop immediately, state what failed verification, and offer concrete recovery options (re-run the upstream node or ask the user to supply the missing artifact).

## Relationship to Loop Engineering

`graph-mapping` and `loop-engineering` are complementary layers:

- `graph-mapping` governs **topology and inter-node contracts** (what nodes exist, how branches fan out/join, what artifacts cross each edge).
- `loop-engineering` governs **runtime control inside deep or cyclic nodes** (exit contracts, context pruning, stall detection, and non-blind retries).

Stack them when running multi-stage agentic pipelines that contain bounded retries or deep research/coding nodes.

## Pre-Delivery Graph Audit

Before presenting a blueprint or declaring an executed stage complete, verify:

- Every node has one clear type and a reachable incoming edge (except the Entry `Gate`).
- Every `Fan-out -> Transform` boundary states its join policy (fail-fast vs. proceed-with-degraded-flag).
- No critical edge relies solely on chat summary prose without a durable artifact or structured record.
- Every `Route` or `Gate` node defines a fallback edge for uncertainty or failure.
- Every cycle has both a `max_iters` cap and a deterministic exit predicate.
- In Execution mode, reported counts match the verified artifact triplet read from disk or tool output.

## Gotchas

- **Prose-only handoffs**: Carrying record lists only in conversational summaries leads to silent drift or fabricated synthesis when files are absent across turns. Always persist and re-verify row-level artifacts.
- **Over-graphing simple tasks**: If a task runs sequentially in 2 to 3 trivial calls with no branching or risk of state loss, execute it directly instead of building a formal graph.
- **Unbounded retry loops**: Adding a "fix and repeat" arrow without `max_iters` and an exit predicate creates silent stalling.
- **Conflating blueprint with execution**: Never report nodes as executed or counts as verified while operating in Blueprint mode.
