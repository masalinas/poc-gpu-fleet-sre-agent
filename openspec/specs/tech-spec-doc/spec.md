# tech-spec-doc Specification

## Purpose

Generates and validates a print-grade, English technical specification PDF (`docs/tech-spec.pdf`) documenting the GPU Fleet SRE Agent architecture, technology stack, safety guardrails, and production readiness, with an introductory cover page, a page-numbered internal Table of Contents, and a hierarchical external PDF outline matching the visual design language of the reference document without using TeX.

## Requirements

### Requirement: Introductory cover page and visual design parity
The generated PDF at `docs/tech-spec.pdf` SHALL open with a dedicated English cover page matching the visual design system of the reference specification, including a top category pill badge, a two-tone bold title, an explanatory subtitle, a horizontal divider, a 2-column technical metadata grid, and consistent page footers across the document.

#### Scenario: Cover page renders on page 1 with project metadata
- **WHEN** `docs/tech-spec.pdf` is generated and inspected on page 1
- **THEN** page 1 displays the pill badge, two-tone English title, subtitle, and a 2-column metadata grid summarizing runtime, agent framework, safety model, LLM providers, cluster interface, and quality gates, followed by a page break before the Table of Contents

#### Scenario: Body sections follow reference visual components
- **WHEN** any major section page in `docs/tech-spec.pdf` is inspected
- **THEN** major sections use dark-navy gradient banners, subsections use distinct blue/slate headings, architecture diagrams appear inside bordered monospace boxes, code blocks appear in dark rounded panels with cyan left borders, tables use dark-navy headers with alternating row shading, and warnings/notes use left-accented callout boxes

### Requirement: Internal Table of Contents with accurate page numbers
The generated PDF SHALL include an internal Table of Contents starting on page 2 listing every major section and subsection in English, with clickable internal links and right-aligned page numbers that match the actual page where each heading appears in the final PDF.

#### Scenario: Every TOC entry shows the exact target page number
- **WHEN** the internal Table of Contents on page 2 is cross-checked against the actual page location of every listed section and subsection
- **THEN** every displayed page number matches the exact 1-based page number of its target heading in `docs/tech-spec.pdf`, and clicking any TOC entry navigates directly to that heading

### Requirement: External PDF outline (sidebar bookmarks)
The generated PDF SHALL embed a hierarchical PDF document outline (bookmarks) accessible from the sidebar panel of standard PDF viewers and editors, covering the Cover Page, Table of Contents, all 9 major sections, and their subsections.

#### Scenario: PDF outline tree mirrors document hierarchy and targets exact pages
- **WHEN** `docs/tech-spec.pdf` is opened in a PDF viewer or inspected programmatically for PDF outlines
- **THEN** the PDF contains a nested outline tree whose entries match the Cover, Table of Contents, and all 9 sections and subsections, with each bookmark resolving to the exact page of its heading

### Requirement: Complete English technical content grounded in the repository
The specification SHALL be written entirely in English and accurately document the repository's architecture, technology stack, safety guardrails, domain abstractions, diagnostic tools, LLM layer, incident scenarios, quality gates, and production readiness across nine numbered sections.

#### Scenario: Technical claims match the actual codebase across all nine sections
- **WHEN** `docs/tech-spec.pdf` is reviewed against `src/gpu_fleet_sre_agent/`, `pyproject.toml`, and `tests/`
- **THEN** it covers all nine agreed sections in English—(1) Executive Overview & Problem Statement, (2) System Architecture & LangGraph Workflow, (3) Technology Stack & Engineering Decisions, (4) Safety Architecture & Defense-in-Depth Guardrails, (5) Domain Model & Cluster Abstraction, (6) Diagnostic Tools & Pluggable LLM Layer, (7) Built-in Incident Scenarios & CLI Walkthroughs, (8) Quality Gates, Testing & Verification, and (9) Production Readiness & Extension Guide—with every diagram, symbol, CLI flag, and command matching the codebase and zero Spanish text

### Requirement: Reproducible TeX-free HTML-to-PDF build pipeline
The repository SHALL provide a reproducible build command that generates `docs/tech-spec.html` and compiles `docs/tech-spec.pdf` using HTML/CSS rendering and PDF outline post-processing without requiring TeX or LaTeX tools.

#### Scenario: Re-running the build script regenerates the PDF cleanly
- **WHEN** a developer runs the generator script from the repository root
- **THEN** it produces `docs/tech-spec.html` and `docs/tech-spec.pdf` cleanly with zero TeX invocations, verifies that all named destinations resolve, and exits with status 0
