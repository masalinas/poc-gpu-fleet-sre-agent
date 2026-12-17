# Tasks

## 1. HTML/CSS Design System & Build Pipeline (`scripts/generate_html_pdf.py`)

- [x] 1.1 Create `scripts/generate_html_pdf.py` implementing the reference HTML5/CSS3 design system (A4 `@page` with running footers, `Inter` + `JetBrains Mono` typography with system fallbacks, flexbox `.cover` with pill badge + two-tone title + 2x3 metadata grid, `.toc` card with dotted leaders and right-aligned page numbers, `.section-banner` gradient headers, `.diagram-box`, dark `<pre>` blocks, `.alert-*` callouts, and `#1e293b` tables) and verify the script syntax with `python3 -m py_compile scripts/generate_html_pdf.py`
- [x] 1.2 Implement headless Chrome discovery (system Chrome/Chromium with fallback to Puppeteer-cached Chrome) and the 2-pass build loop using `pypdf` to resolve exact 1-based page numbers from `named_destinations`, inject them into the internal TOC HTML, verify page-number stability across passes, and write hierarchical sidebar bookmarks (`Cover`, `Table of Contents`, and all 9 sections/subsections) into `docs/tech-spec.pdf`; verify that running `python3 scripts/generate_html_pdf.py` exits with status 0 and produces `docs/tech-spec.html` and `docs/tech-spec.pdf`

## 2. English Technical Specification Content (9 Sections)

- [x] 2.1 Author Cover Page, Internal Table of Contents (generated from `OUTLINE_STRUCTURE`), Section 1 (Executive Overview & Problem Statement), Section 2 (System Architecture & LangGraph Workflow with 7-node ASCII state graph, `GpuSreAgentState`, reducers, checkpointing, and repo layout), and Section 3 (Technology Stack & Engineering Decisions matrix) in English grounded in `src/gpu_fleet_sre_agent/` and `pyproject.toml`, and verify all section anchors resolve in Pass 1/Pass 2
- [x] 2.2 Author Section 4 (Safety Architecture & Defense-in-Depth Guardrails across all 4 layers), Section 5 (Domain Model & Cluster Abstraction covering Pydantic v2 schemas, discriminated union `ProposedAction`, `ReadOnlyClusterAdapter`/`ClusterAdapter`, and `MockGpuClusterAdapter`), and Section 6 (Diagnostic Tools & Pluggable LLM Layer covering the 3 `StructuredTool`s, `ScriptedGpuSreChatModel`, and Gemini/OpenAI factory) in English, and verify all referenced symbols match `src/gpu_fleet_sre_agent/`
- [x] 2.3 Capture real CLI run output for `xid-79` (`--auto-decision approve`), `oom-killed`, and `gpu-fragmentation` via `uv run gpu-fleet-sre-agent`, and author Section 7 (Built-in Incident Scenarios & CLI Walkthroughs), Section 8 (Quality Gates, Testing & Verification), and Section 9 (Production Readiness & Extension Guide) in English, then regenerate `docs/tech-spec.pdf` and verify zero unresolved anchors

## 3. End-to-End Verification & Visual Audit

- [x] 3.1 Run automated PDF verification via `python3` + `pypdf` to confirm: (a) `docs/tech-spec.pdf` exists and has a non-empty hierarchical sidebar outline covering Cover, TOC, and all 9 sections/subsections, (b) every internal TOC page number on page 2 matches its actual destination page in the PDF, and (c) zero Spanish strings or placeholder tokens (`00`, `TBD`) remain
- [x] 3.2 Visually inspect the rendered pages of `docs/tech-spec.pdf` (Cover, TOC, section banners, ASCII diagrams, tables, code blocks, callouts, and footers) using `read_file` to confirm visual parity with `k8s-cluster-kubeadm.pdf` and fix any layout/pagination issues before final regeneration
- [x] 3.3 Run existing repository quality gates (`uv run pytest`, `uv run mypy src tests`, `uv run ruff check src tests`) to verify zero regressions across the project
