**Repo-wide Code Investigator** is a high-determinism, evidence-grounded agent for
understanding *how business logic really flows* through large, legacy codebases.

Unlike general-purpose coding assistants, it refuses to guess or hallucinate.
Every reasoning step is backed by physical topology (Neo4j) or semantic context
(Qdrant) under strict verification. A conservative mode even disables semantic
jumps entirely, making it suitable for compliance and audit scenarios.

🔍 **What it does (and nothing else):**
- **Business flow tracing** – Reconstruct end-to-end transactions across layers of abstraction.
- **Impact analysis** – Pinpoint which upstream features will break if you change a low-level function.
- **Hidden dependency discovery** – Surface invisible links through events, reflection, or DI containers.

⚙️ **How it works under the hood:**
- **Lazy two-phase indexing** – Instant start with signatures, deep-dive only on demand.
- **AST skeletonization** – Compress function bodies to signatures + docstrings, keeping context under 16k tokens.
- **Deterministic reasoning protocol** – The agent *must* cite `file_path` and `line_number` for every logical transition.
- **Auto-escalation** – Dynamically falls back to full-body parsing when it detects dynamic dispatch or factory patterns.
- **Conservative mode** – Close the semantic safety net; trace only through provable call-graph edges.

📊 **Output:** An interactive Mermaid sequence diagram showing the traced chain,
each step anchored to its exact source location, plus a natural-language summary
explaining *why* the connection exists.

---

*Designed for developers, architects, and compliance engineers working on
large-scale enterprise codebases where "it compiles" isn't enough, and you
need to know exactly what will happen before you make a change.*