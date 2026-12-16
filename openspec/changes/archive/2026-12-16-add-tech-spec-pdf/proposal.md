# Proposal

## Why

The GPU Fleet SRE Agent codebase now implements a complete async Python 3.12 + LangChain + LangGraph architecture with strict read-only triage isolation, policy guardrails, and native Human-in-the-Loop (HITL) remediation, yet lacks a formal, shareable technical specification document for architecture reviews, onboarding, and engineering stakeholders. Creating a reproducible, print-grade English PDF specification (`docs/tech-spec.pdf`) matching the established visual style of `k8s-cluster-kubeadm.pdf` (HTML5/CSS3 + headless Chrome + `pypdf`, zero TeX) provides a durable architectural reference with full internal and sidebar navigation.

## What Changes

- Add a reproducible Python HTML-to-PDF build script (`scripts/generate_html_pdf.py`) using the exact toolchain of the reference document: HTML5/CSS3, headless Google Chrome (`--print-to-pdf`), and `pypdf` for named-destination page resolution and PDF outline injection—with zero TeX/LaTeX dependencies.
- Generate the styled English HTML source (`docs/tech-spec.html`) and compiled PDF specification (`docs/tech-spec.pdf`) featuring:
  - An introductory cover page with pill badge, two-tone title, subtitle, and 2x3 technical metadata grid.
  - An internal Table of Contents on page 2 with clickable section links, dotted leaders, and exact right-aligned page numbers resolved automatically via a 2-pass build.
  - An external hierarchical PDF outline (bookmarks) visible in the PDF viewer/editor sidebar panel.
  - Nine comprehensive English technical sections covering Executive Overview, System Architecture & LangGraph Workflow, Technology Stack & Engineering Decisions, Safety Architecture & Guardrails, Domain Model & Cluster Abstraction, Diagnostic Tools & Pluggable LLM Layer, Built-in Incident Scenarios & CLI Walkthroughs, Quality Gates & Testing, and Production Readiness & Extension Guide.

## Capabilities

### New Capabilities
- `tech-spec-doc`: Reproducible generation and verification of the English technical specification PDF (`docs/tech-spec.pdf`) using HTML5/CSS3, headless Chrome, and `pypdf` with a styled cover page, page-numbered internal Table of Contents, and hierarchical PDF sidebar bookmarks.

### Modified Capabilities
<!-- None: existing runtime specs (gpu-fleet-adapter, guarded-remediation, sre-triage-agent) are unchanged. -->

## Impact

- **New files**: `scripts/generate_html_pdf.py`, `docs/tech-spec.html`, `docs/tech-spec.pdf`.
- **Runtime code**: No changes to `src/gpu_fleet_sre_agent/` or existing tests; `pytest`, `mypy --strict`, and `ruff` remain unaffected.
- **External build tooling**: Uses locally installed Google Chrome (`/usr/bin/google-chrome` with fallback to Puppeteer-cached Chrome) and system `python3` with `pypdf` (v5.9.0); no new runtime dependencies added to `pyproject.toml`.
