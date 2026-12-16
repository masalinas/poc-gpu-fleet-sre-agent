# Design

## Context

See `proposal.md` for motivation and scope. We need to generate `docs/tech-spec.pdf` in English with the exact visual identity and tooling of the reference document (`/home/miguel/git/poc-training-k8s-cluster-kubeadm/k8s-cluster-kubeadm.pdf`), which was produced by a Python script (`scripts/generate_html_pdf.py`) generating HTML5/CSS3, compiled via headless Google Chrome (`--headless --print-to-pdf`), and post-processed with `pypdf` for hierarchical PDF bookmarks.

Observed environment facts:
- Google Chrome is installed at `/usr/bin/google-chrome` (symlinked to `/opt/google/chrome/google-chrome`), with Puppeteer Chrome binaries also present under `/home/miguel/.cache/puppeteer/chrome/*/chrome-linux64/chrome` as a fallback.
- System `python3` has `pypdf` v5.9.0 installed (the project `.venv` managed by `uv` does not include `pypdf`, keeping runtime dependencies clean).
- TeX/LaTeX is explicitly excluded per user constraint.

## Goals / Non-Goals

**Goals:**
- Replicate the exact CSS design system from the reference generator (`Inter` + `JetBrains Mono` typography with system fallbacks, A4 `@page` margins and running footers, flexbox `.cover`, `.badge`, `.cover-meta`, `.section-banner` gradient `#0f172a -> #1e3a8a`, `.diagram-box`, dark `#0f172a` `<pre>` blocks with `#38bdf8` accent, `.alert-*` variants, `#1e293b` tables, `.toc` card).
- Deliver an **internal Table of Contents with exact right-aligned page numbers and dotted leaders** (improving upon the reference PDF, which omitted page numbers in its HTML TOC).
- Deliver an **external hierarchical PDF outline** (bookmarks in the PDF viewer sidebar) matching the full 9-section hierarchy plus Cover and Table of Contents.
- Ground every diagram, table, code snippet, and CLI walkthrough in the real Python 3.12 codebase under `src/gpu_fleet_sre_agent/`.
- Verify the generated PDF both programmatically (`pypdf` outline + page-number cross-check + English text check) and visually (page-by-page inspection).

**Non-Goals:**
- Modifying any runtime code in `src/gpu_fleet_sre_agent/` or adding PDF libraries to `pyproject.toml` runtime dependencies.
- Using TeX, LaTeX, Pandoc, or installing new browser/PDF packages.
- Adding screenshots of external UIs (this project is a headless Python CLI/agent; rich ASCII diagrams, tables, architecture flows, and real CLI outputs are the primary visual elements).

## Decisions

### 1. Same Toolchain as Reference: Python HTML Generator + Headless Chrome + `pypdf`
- **Choice**: Author `scripts/generate_html_pdf.py` (invoked with system `python3` so `pypdf` 5.9.0 is available without touching `pyproject.toml`), writing `docs/tech-spec.html` and compiling `docs/tech-spec.pdf` via headless Chrome.
- **Browser discovery order**: Check `/usr/bin/google-chrome`, `/usr/bin/google-chrome-stable`, `/usr/bin/chromium`, `/usr/bin/chromium-browser`, then fall back to the newest `~/.cache/puppeteer/chrome/*/chrome-linux64/chrome` binary so the script works both in host and restricted environments.
- **Alternatives considered**:
  - *XeLaTeX/LuaLaTeX*: Rejected explicitly by the user; does not match the reference pipeline.
  - *WeasyPrint*: Not installed locally and differs from the reference toolset.

### 2. Deterministic 2-Pass Build for Exact Internal TOC Page Numbers
- **Choice**: Render the document in two headless Chrome passes:
  1. **Pass 1**: Generate HTML where every TOC entry renders a placeholder page number (e.g., `00`) inside a flex row (`title` + dotted leader `.toc-dots` + right-aligned `.toc-page`). Compile to a temporary PDF (`/tmp/tech-spec-pass1.pdf`). Use `pypdf.PdfReader` to read `reader.named_destinations` and resolve the exact 1-based page number (`reader.get_destination_page_number(dest) + 1`) for every section/subsection HTML `id`.
  2. **Pass 2**: Re-render `docs/tech-spec.html` substituting the exact 1-based page numbers into every `.toc-page` element. Compile the final `docs/tech-spec.pdf`. Re-read `named_destinations` with `pypdf`, assert that every destination page matches Pass 1 (catching any unexpected TOC overflow), and inject the hierarchical sidebar outline (`writer.add_outline_item(...)`) including `Cover` (page 1), `Table of Contents` (page 2), and all 9 sections + subsections.
- **Why this works reliably**: `.cover` has `page-break-after: always` (always Page 1) and `.toc` is styled compactly to fit comfortably on Page 2 with `page-break-after: always` (always Page 2). Because replacing `00` with a 1–2 digit page number inside fixed-width `.toc-page` spans never alters line wrapping or TOC height, body content starts on Page 3 identically in Pass 1 and Pass 2.
- **Alternative considered**: CSS `target-counter(attr(href), page)` is not supported by Chromium's print engine, making the 2-pass `pypdf` named-destination lookup the cleanest, zero-dependency, exact solution.

### 3. Single Source of Truth for Section Metadata (`OUTLINE_STRUCTURE`)
- **Choice**: Define the 9-section + subsection tree once in `OUTLINE_STRUCTURE` inside `scripts/generate_html_pdf.py`. Both the internal HTML `.toc` renderer and the `pypdf` sidebar bookmark injector consume the exact same structure and `id` anchors (`sec-1`, `sec-1-1`, ..., `sec-9-3`).
- **Benefit**: Eliminates drift between internal TOC labels, HTML heading IDs, and external PDF sidebar bookmarks.

### 4. Document Content Blueprint (9 Sections, 100% English)
1. **Executive Overview & Problem Statement** (`sec-1`): H100/B200 operational failure modes, cost of hallucinated mutations, core thesis of structural triage/mutation separation.
2. **System Architecture & LangGraph Workflow** (`sec-2`): End-to-end ASCII state-machine diagram (7 nodes + conditional edges), `GpuSreAgentState` schema & reducers (`add_messages`, `operator.add`), `MemorySaver` + `JsonPlusSerializer` msgpack allowlist, repository & package layout.
3. **Technology Stack & Engineering Decisions** (`sec-3`): Stack matrix and architectural rationale covering Python 3.12+, LangChain Core, LangGraph, Pydantic v2, `uv`, `hatchling`, `mypy --strict`, `ruff`, `pytest-asyncio`.
4. **Safety Architecture & Defense-in-Depth Guardrails** (`sec-4`): The 4-layer safety model (`ReadOnlyClusterAdapter` static Protocol boundary, deterministic `evaluate_remediation_policy` blast-radius `<= 1` node + resource existence check, native `interrupt()` / `Command(resume=...)` HITL gate with `DryRunActionPreview`, immutable UTC `AuditEntry` trail).
5. **Domain Model & Cluster Abstraction** (`sec-5`): Pydantic v2 entity tables (`GpuNode`, `GpuPod`, `NodeGpuTelemetry`, `TriageDiagnosis`, discriminated union `ProposedAction`, `ClusterError` codes), `ReadOnlyClusterAdapter` vs. `ClusterAdapter` protocols, `MockGpuClusterAdapter` deep-copy isolation.
6. **Diagnostic Tools & Pluggable LLM Layer** (`sec-6`): The 3 read-only `StructuredTool`s (`list_gpu_nodes`, `get_pod_status`, `get_gpu_telemetry`) and JSON error handling; `ScriptedGpuSreChatModel` offline deterministic mode, `resolve_provider`/`create_chat_model` for `mock`/`gemini`/`openai`, and fail-fast API key validation.
7. **Built-in Incident Scenarios & CLI Walkthroughs** (`sec-7`): Detailed breakdown of `xid-79` (approve & reject flows), `oom-killed` (advice-only), and `gpu-fragmentation` (advice-only), plus CLI flags, `.env` variables, and real captured CLI execution output.
8. **Quality Gates, Testing & Verification** (`sec-8`): Test suite matrix (`test_agent_graph.py`, `test_diagnostic_tools.py`, `test_mock_adapter.py`, `test_model_factory.py`, `test_remediation_policy.py`), static typing & lint commands (`uv run pytest`, `uv run mypy src tests`, `uv run ruff check src tests`).
9. **Production Readiness & Extension Guide** (`sec-9`): Swapping `MockGpuClusterAdapter` for `kubernetes_asyncio` + Prometheus/DCGM (`httpx`), swapping `MemorySaver` for `AsyncPostgresSaver` keyed by incident `thread_id`, Slack/PagerDuty webhook resume flow, and operational troubleshooting callouts.

## Risks / Trade-offs

- **Offline font loading in headless Chrome**: `@import url('https://fonts.googleapis.com/...')` loads `Inter` and `JetBrains Mono` when Chrome runs with network access (host mode); if run offline/sandboxed, Chrome falls back cleanly to system sans-serif and `DejaVu Sans Mono`. Mitigation: run Chrome with host access (or verify rendered pages visually so fonts look crisp either way) and keep clean fallback font stacks (`'Inter', 'Lato', 'Noto Sans', sans-serif` and `'JetBrains Mono', 'DejaVu Sans Mono', monospace`).
- **Chrome `--no-sandbox` / `--user-data-dir` in Linux environments**: Headless Chrome may fail in restricted sandboxes without host permission. Mitigation: write temporary Chrome profile to `/tmp/chrome-pdf-profile` and request host execution only for the Chrome render step when needed.
- **TOC pagination overflow**: If the TOC had too many subsections and spilled onto Page 3, Pass 2 would shift body page numbers. Mitigation: keep the 9 sections + ~27 concise subsections tightly styled to fit well within Page 2, and assert in the script that Pass 2 page numbers equal Pass 1 page numbers (with an automatic Pass 3 fallback if ever shifted).
- **Keeping `scripts/` outside `src/`**: `pyproject.toml` restricts `mypy` and `ruff` to `src tests` and wheel packaging to `src/gpu_fleet_sre_agent`, so `scripts/generate_html_pdf.py` does not interfere with package builds or strict mypy checks while remaining clean Python 3.12+.
