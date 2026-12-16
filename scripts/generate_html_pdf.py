#!/usr/bin/env python3
"""Generate docs/tech-spec.html and docs/tech-spec.pdf for GPU Fleet SRE Agent.

Uses the same TeX-free toolchain as the reference specification:
HTML5/CSS3 -> Headless Chrome (--print-to-pdf) -> pypdf (2-pass TOC page resolution
and hierarchical PDF sidebar outline injection).
"""

from __future__ import annotations

import glob
import html
import os
import shutil
import subprocess
import sys
import tempfile
from typing import Any

WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DOCS_DIR = os.path.join(WORKSPACE_DIR, "docs")
HTML_PATH = os.path.join(DOCS_DIR, "tech-spec.html")
PDF_PATH = os.path.join(DOCS_DIR, "tech-spec.pdf")

OUTLINE_STRUCTURE: list[dict[str, Any]] = [
    {
        "title": "1. Executive Overview & Problem Statement",
        "id": "sec-1",
        "children": [
            {"title": "1.1 Operational Risk in Large-Scale GPU Fleets", "id": "sec-1-1"},
            {
                "title": "1.2 Architectural Philosophy: Autonomous Triage vs. Guarded Mutation",
                "id": "sec-1-2",
            },
            {"title": "1.3 Target Audience & System Scope", "id": "sec-1-3"},
        ],
    },
    {
        "title": "2. System Architecture & LangGraph Workflow",
        "id": "sec-2",
        "children": [
            {"title": "2.1 End-to-End State Graph Topology", "id": "sec-2-1"},
            {"title": "2.2 State Schema, Reducers & Node Contracts", "id": "sec-2-2"},
            {"title": "2.3 Checkpointing & Msgpack Serialization Allowlist", "id": "sec-2-3"},
            {"title": "2.4 Repository & Package Structure", "id": "sec-2-4"},
        ],
    },
    {
        "title": "3. Technology Stack & Engineering Decisions",
        "id": "sec-3",
        "children": [
            {"title": "3.1 Core Runtime & Framework Matrix", "id": "sec-3-1"},
            {"title": "3.2 Why Python 3.12+, LangGraph & Pydantic v2", "id": "sec-3-2"},
            {"title": "3.3 Dependency, Build & Quality Tooling", "id": "sec-3-3"},
        ],
    },
    {
        "title": "4. Safety Architecture & Defense-in-Depth Guardrails",
        "id": "sec-4",
        "children": [
            {
                "title": "4.1 Layer 1: Static Read-Only Boundary (ReadOnlyClusterAdapter)",
                "id": "sec-4-1",
            },
            {"title": "4.2 Layer 2: Deterministic Remediation Policy Engine", "id": "sec-4-2"},
            {
                "title": "4.3 Layer 3: Native LangGraph interrupt() HITL Gate & Dry-Run Preview",
                "id": "sec-4-3",
            },
            {"title": "4.4 Layer 4: Structured UTC Audit Trail", "id": "sec-4-4"},
        ],
    },
    {
        "title": "5. Domain Model & Cluster Abstraction",
        "id": "sec-5",
        "children": [
            {"title": "5.1 Core Pydantic v2 Domain Schemas", "id": "sec-5-1"},
            {"title": "5.2 Discriminated Remediation Actions & Structured Errors", "id": "sec-5-2"},
            {
                "title": "5.3 ClusterAdapter Protocol & MockGpuClusterAdapter Simulator",
                "id": "sec-5-3",
            },
        ],
    },
    {
        "title": "6. Diagnostic Tools & Pluggable LLM Layer",
        "id": "sec-6",
        "children": [
            {"title": "6.1 Read-Only LangChain Diagnostic Tools", "id": "sec-6-1"},
            {
                "title": "6.2 Deterministic Offline Model (ScriptedGpuSreChatModel)",
                "id": "sec-6-2",
            },
            {"title": "6.3 Live Provider Factory (Gemini & OpenAI)", "id": "sec-6-3"},
        ],
    },
    {
        "title": "7. Built-in Incident Scenarios & CLI Walkthroughs",
        "id": "sec-7",
        "children": [
            {
                "title": "7.1 Scenario Matrix: xid-79, oom-killed & gpu-fragmentation",
                "id": "sec-7-1",
            },
            {"title": "7.2 CLI Reference & Environment Configuration", "id": "sec-7-2"},
            {"title": "7.3 Captured End-to-End Execution Benchmarks", "id": "sec-7-3"},
        ],
    },
    {
        "title": "8. Quality Gates, Testing & Verification",
        "id": "sec-8",
        "children": [
            {"title": "8.1 Automated Async Test Suite Coverage", "id": "sec-8-1"},
            {"title": "8.2 Static Type Checking, Linting & CI Gate Commands", "id": "sec-8-2"},
        ],
    },
    {
        "title": "9. Production Readiness & Extension Guide",
        "id": "sec-9",
        "children": [
            {"title": "9.1 Implementing a Live Kubernetes & NVIDIA DCGM Adapter", "id": "sec-9-1"},
            {
                "title": "9.2 Durable Checkpointing & Async Webhook HITL Approvals",
                "id": "sec-9-2",
            },
            {"title": "9.3 Operational Pitfalls & Troubleshooting Reference", "id": "sec-9-3"},
        ],
    },
]

CSS_STYLES = r"""
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500;700&display=swap');

    @page {
      size: A4 portrait;
      margin: 18mm 14mm 18mm 14mm;
      @bottom-right {
        content: "Page " counter(page);
        font-family: 'Inter', 'Lato', 'Noto Sans', sans-serif;
        font-size: 8pt;
        color: #64748b;
      }
      @bottom-left {
        content: "GPU Fleet SRE Agent — Technical Specification (v0.1.0)";
        font-family: 'Inter', 'Lato', 'Noto Sans', sans-serif;
        font-size: 8pt;
        color: #64748b;
      }
    }

    * {
      box-sizing: border-box;
    }

    body {
      font-family: 'Inter', 'Lato', 'Noto Sans', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      font-size: 9.8pt;
      line-height: 1.54;
      color: #1e293b;
      background-color: #ffffff;
      margin: 0;
      padding: 0;
    }

    /* Cover Page */
    .cover {
      page-break-after: always;
      display: flex;
      flex-direction: column;
      justify-content: center;
      min-height: 92vh;
      padding: 36px 18px;
    }

    .badge-pill {
      display: inline-block;
      align-self: flex-start;
      background-color: #e0f2fe;
      color: #0369a1;
      font-weight: 700;
      font-size: 8.8pt;
      padding: 6px 14px;
      border-radius: 9999px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      margin-bottom: 24px;
    }

    .cover h1 {
      font-size: 27pt;
      font-weight: 800;
      line-height: 1.15;
      color: #0f172a;
      margin: 0 0 16px 0;
      letter-spacing: -0.02em;
    }

    .cover h1 span {
      color: #326ce5;
    }

    .cover .subtitle {
      font-size: 13pt;
      font-weight: 400;
      color: #475569;
      margin-bottom: 36px;
      line-height: 1.45;
      max-width: 96%;
    }

    .cover-meta {
      border-top: 2px solid #e2e8f0;
      padding-top: 24px;
      margin-top: 28px;
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 18px 24px;
    }

    .meta-item {
      font-size: 9.4pt;
    }

    .meta-label {
      color: #64748b;
      font-weight: 600;
      text-transform: uppercase;
      font-size: 7.8pt;
      letter-spacing: 0.06em;
    }

    .meta-val {
      color: #0f172a;
      font-weight: 600;
      margin-top: 3px;
    }

    /* Internal Table of Contents */
    .toc {
      background-color: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 8px;
      padding: 14px 18px;
      margin-bottom: 16px;
      page-break-after: always;
      font-size: 8.2pt;
    }

    .toc h2 {
      margin-top: 0;
      font-size: 13pt;
      margin-bottom: 10px;
      padding-bottom: 5px;
      border-bottom: 2px solid #cbd5e1;
      color: #0f172a;
    }

    .toc-list {
      list-style: none;
      padding-left: 0;
      margin: 0;
    }

    .toc-item {
      margin-bottom: 4.5px;
      font-weight: 600;
      color: #1e3a8a;
    }

    .toc-sublist {
      list-style: none;
      padding-left: 14px;
      margin-top: 1.5px;
      margin-bottom: 3.5px;
    }

    .toc-subitem {
      font-weight: 400;
      color: #475569;
      margin-bottom: 1.5px;
      line-height: 1.32;
    }

    .toc-row {
      display: flex;
      align-items: baseline;
      width: 100%;
      color: inherit;
      text-decoration: none;
    }

    .toc-row:hover {
      color: #326ce5;
    }

    .toc-title {
      flex-shrink: 0;
    }

    .toc-dots {
      flex-grow: 1;
      border-bottom: 1px dotted #cbd5e1;
      margin: 0 7px;
      min-width: 14px;
      position: relative;
      top: -2px;
    }

    .toc-page {
      flex-shrink: 0;
      min-width: 20px;
      text-align: right;
      font-variant-numeric: tabular-nums;
      font-weight: 600;
      color: #334155;
    }

    /* Section Banners & Headings */
    h2 {
      font-size: 15.5pt;
      font-weight: 700;
      color: #0f172a;
      border-bottom: 2px solid #e2e8f0;
      padding-bottom: 6px;
      margin-top: 24px;
      margin-bottom: 12px;
      page-break-after: avoid;
    }

    .section-banner {
      background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
      color: #ffffff;
      padding: 14px 18px;
      border-radius: 8px;
      margin-top: 22px;
      margin-bottom: 16px;
      page-break-inside: avoid;
      page-break-after: avoid;
    }

    .section-banner.page-break {
      margin-top: 0;
      page-break-before: always;
    }

    .section-banner.first-section {
      margin-top: 0;
    }

    .section-banner h2 {
      color: #ffffff;
      border: none;
      padding: 0;
      margin: 0;
      font-size: 15pt;
    }

    .section-banner p {
      color: #93c5fd;
      margin: 4px 0 0 0;
      font-size: 8.8pt;
      line-height: 1.4;
    }

    h3 {
      font-size: 11.6pt;
      font-weight: 600;
      color: #1e3a8a;
      margin-top: 16px;
      margin-bottom: 7px;
      page-break-after: avoid;
    }

    h4 {
      font-size: 10pt;
      font-weight: 600;
      color: #334155;
      margin-top: 12px;
      margin-bottom: 5px;
      page-break-after: avoid;
    }

    p {
      margin-top: 0;
      margin-bottom: 9px;
    }

    ul, ol {
      margin-top: 0;
      margin-bottom: 10px;
      padding-left: 20px;
    }

    li {
      margin-bottom: 3.5px;
      page-break-inside: avoid;
    }

    .nowrap {
      white-space: nowrap;
    }

    .page-break-heading {
      page-break-before: always;
      margin-top: 0;
    }

    /* Code Blocks & Inline Code */
    pre {
      background-color: #0f172a;
      color: #f8fafc;
      font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
      font-size: 7.7pt;
      line-height: 1.44;
      padding: 11px 14px;
      border-radius: 6px;
      border-left: 4px solid #38bdf8;
      margin: 8px 0 13px 0;
      page-break-inside: avoid;
      box-shadow: 0 1px 3px rgba(0, 0, 0, 0.08);
      white-space: pre-wrap !important;
      overflow-wrap: break-word !important;
      word-break: normal !important;
      overflow: visible !important;
    }

    pre.allow-break {
      page-break-inside: auto;
    }

    code {
      font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
      font-size: 8.3pt;
      background-color: #f1f5f9;
      color: #0f172a;
      padding: 1.5px 4.5px;
      border-radius: 4px;
      border: 1px solid #e2e8f0;
      overflow-wrap: break-word;
    }

    pre code {
      background-color: transparent;
      color: inherit;
      padding: 0;
      border: none;
      font-size: inherit;
      white-space: pre-wrap !important;
    }

    /* ASCII Diagram Boxes */
    .diagram-box {
      background-color: #f8fafc;
      border: 1px solid #cbd5e1;
      border-radius: 6px;
      padding: 11px 13px;
      font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
      font-size: 7.1pt;
      line-height: 1.36;
      color: #0f172a;
      margin: 10px 0 14px 0;
      page-break-inside: avoid;
      white-space: pre;
      overflow: visible !important;
    }

    /* Callout Alerts */
    .alert {
      padding: 11px 14px;
      border-radius: 6px;
      margin: 12px 0;
      font-size: 8.9pt;
      page-break-inside: avoid;
      border-left: 4px solid;
    }

    .alert-warning {
      background-color: #fffbeb;
      border-color: #f59e0b;
      color: #92400e;
    }

    .alert-important {
      background-color: #fef2f2;
      border-color: #ef4444;
      color: #991b1b;
    }

    .alert-note {
      background-color: #f0f9ff;
      border-color: #0284c7;
      color: #075985;
    }

    .alert-caution {
      background-color: #fef2f2;
      border-color: #dc2626;
      color: #7f1d1d;
    }

    .alert-neutral {
      background-color: #f8fafc;
      border-color: #1e293b;
      color: #1e293b;
    }

    .alert-title {
      font-weight: 700;
      margin-bottom: 4px;
      text-transform: uppercase;
      font-size: 7.9pt;
      letter-spacing: 0.05em;
    }

    /* Tables */
    table {
      width: 100%;
      border-collapse: collapse;
      margin: 10px 0 14px 0;
      font-size: 8.5pt;
      page-break-inside: avoid;
    }

    table.allow-break {
      page-break-inside: auto;
    }

    table.allow-break tr {
      page-break-inside: avoid;
    }

    th, td {
      border: 1px solid #cbd5e1;
      padding: 6.5px 8.5px;
      text-align: left;
      vertical-align: top;
    }

    th {
      background-color: #1e293b;
      color: #ffffff;
      font-weight: 600;
    }

    tr:nth-child(even) {
      background-color: #f8fafc;
    }

    .tag-pill {
      display: inline-block;
      font-size: 7.4pt;
      font-weight: 600;
      padding: 1.5px 6px;
      border-radius: 4px;
      text-transform: uppercase;
      letter-spacing: 0.03em;
    }

    .tag-crit {
      background-color: #fee2e2;
      color: #991b1b;
    }

    .tag-high {
      background-color: #fef3c7;
      color: #92400e;
    }

    .tag-safe {
      background-color: #dcfce7;
      color: #166534;
    }

    .tag-info {
      background-color: #e0f2fe;
      color: #075985;
    }

    @media print {
      * {
        overflow: visible !important;
        overflow-x: visible !important;
      }
      ::-webkit-scrollbar {
        display: none !important;
        width: 0 !important;
        height: 0 !important;
      }
    }
"""


def render_toc_html(page_map: dict[str, int]) -> str:
    """Render the internal Table of Contents card from OUTLINE_STRUCTURE."""
    items_html: list[str] = []
    for section in OUTLINE_STRUCTURE:
        sec_id = section["id"]
        sec_title = html.escape(section["title"])
        sec_page = str(page_map.get(sec_id, 0)).rjust(2, "0") if sec_id not in page_map else str(page_map[sec_id])

        sub_rows: list[str] = []
        for child in section.get("children", []):
            child_id = child["id"]
            child_title = html.escape(child["title"])
            child_page = (
                str(page_map[child_id]) if child_id in page_map else "00"
            )
            sub_rows.append(
                f'          <li class="toc-subitem">'
                f'<a class="toc-row" href="#{child_id}">'
                f'<span class="toc-title">{child_title}</span>'
                f'<span class="toc-dots"></span>'
                f'<span class="toc-page">{child_page}</span>'
                f"</a></li>"
            )

        sublist_block = ""
        if sub_rows:
            sublist_block = (
                '\n        <ul class="toc-sublist">\n'
                + "\n".join(sub_rows)
                + "\n        </ul>"
            )

        items_html.append(
            f'      <li class="toc-item">'
            f'<a class="toc-row" href="#{sec_id}">'
            f'<span class="toc-title">{sec_title}</span>'
            f'<span class="toc-dots"></span>'
            f'<span class="toc-page">{sec_page}</span>'
            f"</a>{sublist_block}\n      </li>"
        )

    return (
        '  <div class="toc" id="toc">\n'
        "    <h2>Table of Contents</h2>\n"
        '    <ul class="toc-list">\n'
        + "\n".join(items_html)
        + "\n    </ul>\n"
        "  </div>"
    )


BODY_SECTIONS_HTML = r"""
  <!-- ===================================================================== -->
  <!-- SECTION 1                                                             -->
  <!-- ===================================================================== -->
  <div class="section-banner first-section" id="sec-1">
    <h2>1. Executive Overview &amp; Problem Statement</h2>
    <p>Architectural rationale for separating autonomous GPU incident diagnosis from policy-checked, human-approved cluster mutations.</p>
  </div>

  <h3 id="sec-1-1">1.1 Operational Risk in Large-Scale GPU Fleets</h3>
  <p>
    Operating distributed training and fine-tuning fleets on high-density accelerator nodes (such as 8x NVIDIA H100 80GB HBM3 or B200 servers) presents a distinct Site Reliability Engineering (SRE) challenge. Training runs routinely span dozens of GPUs and accumulate hours of compute state between checkpoints. When a pod enters <code>CrashLoopBackOff</code> or stalls in <code>Pending</code>, on-call engineers must rapidly correlate Kubernetes scheduler/kubelet events with low-level NVIDIA Data Center GPU Manager (DCGM) hardware telemetry.
  </p>
  <p>
    Naive automation—or granting an autonomous LLM agent direct write permissions to the Kubernetes API server—introduces unacceptable operational blast radius. Three recurring failure modes look deceptively similar from pod-level alerts alone, yet demand fundamentally different actions:
  </p>
  <ul>
    <li><strong>Hardware GPU Faults (e.g., NVIDIA Xid 79 / Double-Bit ECC Errors):</strong> A physical GPU falls off the PCIe/NVLink bus, causing NCCL failures across ranks. The node must be cordoned immediately and the workload rescheduled onto a healthy node.</li>
    <li><strong>Host or Container Memory Exhaustion (<code>OOMKilled</code>):</strong> A training script exceeds its container RAM limit (exit code 137) during checkpoint loading while GPU hardware telemetry remains completely clean (0 Xid, 0 ECC errors). Cordoning the node destroys healthy fleet capacity without fixing the bug.</li>
    <li><strong>Multi-GPU Scheduling Fragmentation:</strong> An 8-GPU full-node job remains <code>Pending</code> with <code>Insufficient nvidia.com/gpu</code> even when 12 GPUs are free across three 8-GPU nodes (4 free per node). Node mutations cannot fix scheduling topology; bin-packing or Kueue gang scheduling is required.</li>
  </ul>

  <div class="alert alert-important">
    <div class="alert-title">Critical Risk: Hallucinated Cluster Mutations</div>
    Allowing an LLM to invoke mutating Kubernetes APIs directly (<code>cordon</code>, <code>drain</code>, or pod eviction) risks terminating healthy multi-node training jobs worth thousands of dollars per hour on a single misdiagnosis or prompt injection. Safety must be enforced structurally in code—not merely suggested in a system prompt.
  </div>

  <h3 id="sec-1-2">1.2 Architectural Philosophy: Autonomous Triage vs. Guarded Mutation</h3>
  <p>
    The <strong>GPU Fleet SRE Agent</strong> (<code>gpu-fleet-sre-agent</code>) is a reference implementation in strict async <strong>Python 3.12+</strong> using <strong>LangChain</strong>, <strong>LangGraph</strong>, and <strong>Pydantic v2</strong>. Its central architectural invariant is a hard boundary between two operational phases:
  </p>
  <ul>
    <li><strong>Phase 1 — Autonomous Read-Only Triage:</strong> An LLM-driven ReAct loop gathers multi-source evidence exclusively through read-only tools bound to a static <code>ReadOnlyClusterAdapter</code> Protocol. Mutating methods are structurally unreachable during reasoning.</li>
    <li><strong>Phase 2 — Guarded Remediation Workflow:</strong> Any proposed cluster mutation exits the LLM loop as a schema-validated Pydantic action, passes through a deterministic blast-radius policy engine, pauses at a native LangGraph <code>interrupt()</code> Human-in-the-Loop (HITL) gate with a dry-run preview, and only executes after explicit operator approval—followed by automated post-remediation cluster verification and a full UTC audit trail.</li>
  </ul>

  <h3 id="sec-1-3">1.3 Target Audience &amp; System Scope</h3>
  <p>
    This specification serves platform engineers, AI infrastructure architects, and SREs evaluating or extending the agent toward production Kubernetes + DCGM deployments. It documents the implemented <code>v0.1.0</code> codebase under <code>src/gpu_fleet_sre_agent/</code>, its deterministic offline simulation mode, live Gemini/OpenAI provider support, test coverage, and exact integration seams for live cluster adapters and durable PostgreSQL checkpointing.
  </p>

  <!-- ===================================================================== -->
  <!-- SECTION 2                                                             -->
  <!-- ===================================================================== -->
  <div class="section-banner page-break" id="sec-2">
    <h2>2. System Architecture &amp; LangGraph Workflow</h2>
    <p>Seven-node stateful execution graph, typed state reducers, checkpoint serialization security, and modular package structure.</p>
  </div>

  <h3 id="sec-2-1">2.1 End-to-End State Graph Topology</h3>
  <p>
    The entire agent lifecycle is compiled as a LangGraph <code>StateGraph</code> in <code>src/gpu_fleet_sre_agent/agent/graph.py</code> via <code>create_gpu_fleet_sre_agent()</code>. Control flows deterministically through seven async nodes connected by explicit conditional routers:
  </p>

  <div class="diagram-box">                              +-----------------------+
                              |     Incident Input    |
                              | (HumanMessage prompt) |
                              +-----------+-----------+
                                          |
                                          v
                              +-----------------------+
           +----------------->|      triage_llm       | (Bound to READ-ONLY tools ONLY)
           |                  +-----------+-----------+
           |                              |
     tool_calls present                   | no tool_calls OR
     &amp; iterations &lt; 6                     | max_triage_iterations reached
           |                              v
+----------+------------+     +-----------------------+
|    read_only_tools    |     |   synthesize_report   | (Validated Pydantic
| - list_gpu_nodes      |     +-----------+-----------+  TriageDiagnosis + audit)
| - get_pod_status      |                 |
| - get_gpu_telemetry   |      +----------+----------+
+-----------------------+      | 0 proposed_actions  | &gt;= 1 proposed_actions
                               v                     v
                            [ END ]       +-----------------------+
                          (advice_only)   |     policy_check      | (Blast radius &lt;= 1 node,
                                          +-----------+-----------+  target existence verify)
                                                      |
                                         +------------+------------+
                                         | allowed=False           | allowed=True
                                         v                         v
                                      [ END ]           +-----------------------+
                                  (policy_blocked)      |     hitl_approval     | (LangGraph interrupt()
                                                        +-----------+-----------+  + dry-run preview)
                                                                    |
                                                       +------------+------------+
                                                       | approved=False          | approved=True
                                                       v                         v
                                                    [ END ]           +-----------------------+
                                                  (rejected)          |   execute_remediate   |
                                                                      +-----------+-----------+
                                                                                  |
                                                                                  v
                                                                      +-----------------------+
                                                                      |    verify_cluster     |
                                                                      +-----------+-----------+
                                                                                  |
                                                                                  v
                                                                               [ END ]
                                                                          (executed / failed)</div>

  <h3 id="sec-2-2">2.2 State Schema, Reducers &amp; Node Contracts</h3>
  <p>
    Graph state is modeled as <code>GpuSreAgentState(TypedDict, total=False)</code> with explicit LangGraph reducers for append-only fields (<code>messages</code> via <code>add_messages</code>, and <code>audit_log</code> via <code>operator.add</code>). Every node returns a minimal partial state delta:
  </p>

  <table class="allow-break">
    <thead>
      <tr>
        <th style="width: 21%;">Graph Node</th>
        <th style="width: 24%;">Cluster Access</th>
        <th style="width: 55%;">Responsibility &amp; State Updates</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><code>triage_llm</code></td>
        <td>None (LLM only)</td>
        <td>Prepends <code>SYSTEM_PROMPT</code> to conversation history, invokes tool-bound model, appends <code>AIMessage</code>, increments <code>triage_iterations</code> (capped at <code>max_triage_iterations=6</code>).</td>
      </tr>
      <tr>
        <td><code>read_only_tools</code></td>
        <td><code>ReadOnlyClusterAdapter</code></td>
        <td>LangGraph <code>ToolNode</code> executing <code>list_gpu_nodes</code>, <code>get_pod_status</code>, and <code>get_gpu_telemetry</code> concurrently and returning JSON <code>ToolMessage</code> payloads.</td>
      </tr>
      <tr>
        <td><code>synthesize_report</code></td>
        <td>None</td>
        <td>Parses JSON (including markdown-fenced JSON) into <code>TriageDiagnosis</code>; falls back to <code>model.with_structured_output(TriageDiagnosis)</code> if needed. Sets <code>remediation_outcome</code> to <code>"advice_only"</code> or <code>"pending"</code> and appends a <code>triage</code> audit entry.</td>
      </tr>
      <tr>
        <td><code>policy_check</code></td>
        <td><code>ReadOnlyClusterAdapter</code></td>
        <td>Runs <code>evaluate_remediation_policy()</code> against live cluster inventory. Sets <code>policy_evaluation</code>, transitions blocked plans to <code>"policy_blocked"</code>, and records a <code>policy_check</code> audit entry.</td>
      </tr>
      <tr>
        <td><code>hitl_approval</code></td>
        <td>None</td>
        <td>Constructs <code>HitlInterruptPayload</code> (diagnosis, structured previews, formatted text) and suspends execution via <code>interrupt(payload.model_dump())</code>. On resume via <code>Command(resume=...)</code>, validates <code>HumanApprovalDecision</code> and logs <code>hitl_preview</code> + <code>hitl_decision</code> entries.</td>
      </tr>
      <tr>
        <td><code>execute_remediate</code></td>
        <td><code>ClusterAdapter</code> (Write)</td>
        <td>The <strong>only</strong> node invoking mutating adapter methods (<code>cordon_node</code>, <code>reschedule_pod</code>). Isolates per-action exceptions into <code>MutationResult</code> entries, sets <code>"executed"</code> or <code>"failed"</code>, and logs each mutation.</td>
      </tr>
      <tr>
        <td><code>verify_cluster</code></td>
        <td><code>ReadOnlyClusterAdapter</code></td>
        <td>Re-queries cluster nodes and affected pods after mutation, builds a concise <code>verification_summary</code> string, appends a final summary <code>AIMessage</code>, and records a <code>verification</code> audit entry.</td>
      </tr>
    </tbody>
  </table>

  <h3 id="sec-2-3">2.3 Checkpointing &amp; Msgpack Serialization Allowlist</h3>
  <p>
    LangGraph's native <code>interrupt()</code> mechanism requires a checkpointer to persist graph snapshots across pause/resume boundaries keyed by <code>configurable.thread_id</code>. Rather than relying on permissive serialization defaults, <code>create_default_checkpointer()</code> in <code>agent/graph.py</code> configures <code>MemorySaver</code> with an explicit <code>JsonPlusSerializer</code> msgpack allowlist (<code>_ALLOWED_CHECKPOINT_TYPES</code>):
  </p>

  <pre><code>_ALLOWED_CHECKPOINT_TYPES: tuple[tuple[str, str], ...] = (
    ("gpu_fleet_sre_agent.domain.types", "TriageDiagnosis"),
    ("gpu_fleet_sre_agent.domain.types", "CordonNodeAction"),
    ("gpu_fleet_sre_agent.domain.types", "ReschedulePodAction"),
    ("gpu_fleet_sre_agent.domain.types", "DryRunActionPreview"),
    ("gpu_fleet_sre_agent.domain.types", "PolicyEvaluation"),
    ("gpu_fleet_sre_agent.domain.types", "HumanApprovalDecision"),
    ("gpu_fleet_sre_agent.domain.types", "MutationResult"),
    ("gpu_fleet_sre_agent.domain.types", "AuditEntry"),
)

def create_default_checkpointer() -&gt; MemorySaver:
    return MemorySaver(
        serde=JsonPlusSerializer(allowed_msgpack_modules=_ALLOWED_CHECKPOINT_TYPES)
    )</code></pre>

  <h3 id="sec-2-4">2.4 Repository &amp; Package Structure</h3>
  <p>
    The project follows a clean <code>src/</code> layout packaged with <code>hatchling</code>, strictly isolating domain contracts, cluster backends, LLM providers, policy logic, and graph orchestration:
  </p>

  <div class="diagram-box">poc-agent-k8s-gpu-fleet-operator/
├── pyproject.toml                       # Project metadata, deps, CLI entrypoint, mypy/ruff/pytest config
├── .env.example                         # Environment template (LLM_PROVIDER, GOOGLE_API_KEY, OPENAI_API_KEY)
├── src/gpu_fleet_sre_agent/
│   ├── cli.py                           # Async argparse CLI runner &amp; interactive HITL prompt loop
│   ├── domain/types.py                  # Pydantic v2 models, Literal enums, ProposedAction union, ClusterError
│   ├── cluster/
│   │   ├── adapter.py                   # ReadOnlyClusterAdapter &amp; ClusterAdapter async Protocols
│   │   └── mock_adapter.py              # Stateful in-memory simulator (xid-79, oom-killed, gpu-fragmentation)
│   ├── tools/diagnostic_tools.py        # 3 read-only LangChain StructuredTools with JSON error wrapping
│   ├── policy/remediation_policy.py     # Deterministic blast-radius &amp; resource-existence validator + previewer
│   ├── llm/model_factory.py             # ScriptedGpuSreChatModel + Gemini/OpenAI provider factory
│   └── agent/graph.py                   # 7-node LangGraph StateGraph, interrupt() HITL gate &amp; checkpointer
├── tests/                               # 5 pytest-asyncio suites (24 automated tests)
├── scripts/generate_html_pdf.py         # Reproducible HTML5/CSS3 -&gt; Chrome headless -&gt; pypdf spec builder
└── docs/                                # Generated tech-spec.html and tech-spec.pdf</div>

  <!-- ===================================================================== -->
  <!-- SECTION 3                                                             -->
  <!-- ===================================================================== -->
  <div class="section-banner page-break" id="sec-3">
    <h2>3. Technology Stack &amp; Engineering Decisions</h2>
    <p>Dependency inventory, architectural rationale, and static quality tooling declared in pyproject.toml.</p>
  </div>

  <h3 id="sec-3-1">3.1 Core Runtime &amp; Framework Matrix</h3>
  <p>
    Every runtime and development dependency is intentionally minimal, modern, and aligned with production async Python ecosystems:
  </p>

  <table class="allow-break">
    <thead>
      <tr>
        <th style="width: 22%;">Component</th>
        <th style="width: 19%;">Version Constraint</th>
        <th style="width: 20%;">Role</th>
        <th style="width: 39%;">Selection Rationale</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Python</strong></td>
        <td><code>&gt;=3.12</code></td>
        <td>Core Runtime</td>
        <td>Native PEP 695/604 typing, fast asyncio event loop, standard <code>datetime.UTC</code>, first-class AI/ML ecosystem support.</td>
      </tr>
      <tr>
        <td><strong>LangGraph</strong></td>
        <td><code>&gt;=0.4.0</code></td>
        <td>Stateful Agent Graph</td>
        <td>Explicit state transitions, durable checkpointing, and native <code>interrupt()</code> / <code>Command(resume=...)</code> HITL semantics.</td>
      </tr>
      <tr>
        <td><strong>LangChain Core</strong></td>
        <td><code>&gt;=0.3.0</code></td>
        <td>Model &amp; Tool Abstractions</td>
        <td>Provider-agnostic <code>BaseChatModel</code>, <code>StructuredTool</code> schema binding, and uniform message types across mock/live LLMs.</td>
      </tr>
      <tr>
        <td><strong>Pydantic v2</strong></td>
        <td><code>&gt;=2.10.0</code></td>
        <td>Schema Validation</td>
        <td>Rust-backed validation for tool arguments, LLM outputs, discriminated action unions, and checkpoint payload models.</td>
      </tr>
      <tr>
        <td><strong>langchain-google-genai</strong></td>
        <td><code>&gt;=2.0.0</code></td>
        <td>Gemini Adapter</td>
        <td>Official LangChain integration for Google Gemini models (default: <code>gemini-2.5-flash</code>) with <code>SecretStr</code> key handling.</td>
      </tr>
      <tr>
        <td><strong>langchain-openai</strong></td>
        <td><code>&gt;=0.3.0</code></td>
        <td>OpenAI Adapter</td>
        <td>Official LangChain integration for OpenAI chat models (default: <code>gpt-4o-mini</code>) with deterministic <code>temperature=0</code>.</td>
      </tr>
      <tr>
        <td><strong>uv + hatchling</strong></td>
        <td>PEP 621 / <code>uv.lock</code></td>
        <td>Packaging &amp; Env</td>
        <td>Reproducible lockfile resolution, millisecond virtual environment sync, and clean wheel builds of <code>src/gpu_fleet_sre_agent</code>.</td>
      </tr>
      <tr>
        <td><strong>pytest + pytest-asyncio</strong></td>
        <td><code>&gt;=8.3.0</code> / <code>&gt;=0.25.0</code></td>
        <td>Async Test Runner</td>
        <td><code>asyncio_mode = "auto"</code> enables ergonomic async graph, policy, tool, and interrupt/resume integration tests.</td>
      </tr>
      <tr>
        <td><strong>mypy (strict)</strong></td>
        <td><code>&gt;=1.14.0</code></td>
        <td>Static Type Checker</td>
        <td>Statically enforces the <code>ReadOnlyClusterAdapter</code> boundary and catches protocol or schema mismatches before runtime.</td>
      </tr>
      <tr>
        <td><strong>Ruff</strong></td>
        <td><code>&gt;=0.9.0</code></td>
        <td>Linter &amp; Style Gate</td>
        <td>Enforces rules <code>E, F, I, UP, B, SIM</code> at 100-character line length targeting Python 3.12.</td>
      </tr>
    </tbody>
  </table>

  <h3 id="sec-3-2">3.2 Why Python 3.12+, LangGraph &amp; Pydantic v2</h3>
  <p>
    Three core engineering decisions shape the maintainability and safety profile of the system:
  </p>
  <ol>
    <li><strong>Explicit Graph Control over Free-Form Agent Loops:</strong> Traditional ReAct loops let the LLM decide when to invoke every tool—including destructive ones. LangGraph lets us isolate the LLM inside the <code>triage_llm &lt;-&gt; read_only_tools</code> subgraph, while delegating policy validation, approval pausing, cluster mutation, and post-action verification to deterministic Python nodes.</li>
    <li><strong>Structural Typing via <code>typing.Protocol</code> + <code>mypy --strict</code>:</strong> By defining <code>ReadOnlyClusterAdapter</code> and <code>ClusterAdapter(ReadOnlyClusterAdapter)</code> as structural protocols rather than abstract base classes, implementations remain decoupled (no inheritance lock-in) while static type checking proves that diagnostic tools and policy evaluators cannot access mutating methods.</li>
    <li><strong>Pydantic v2 as a Single Contract Layer:</strong> The same Pydantic models validate tool inputs (<code>ListGpuNodesInput</code>, <code>GetPodStatusInput</code>, <code>GetGpuTelemetryInput</code>), parse unstructured or structured LLM diagnoses (<code>TriageDiagnosis</code>), serialize HITL interrupt payloads (<code>HitlInterruptPayload</code>), and enforce checkpoint deserialization allowlists.</li>
  </ol>

  <div class="alert alert-note">
    <div class="alert-title">Zero-Key Offline Determinism</div>
    By implementing <code>ScriptedGpuSreChatModel</code> as a real <code>BaseChatModel</code> subclass (not a bypassed test stub), every CI run and local demo executes the real LangGraph state machine, real <code>ToolNode</code> invocations, real Pydantic tool validation, real policy evaluation, and real <code>interrupt()</code> checkpointing without external API calls or costs.
  </div>

  <h3 id="sec-3-3">3.3 Dependency, Build &amp; Quality Tooling</h3>
  <p>
    <code>pyproject.toml</code> exposes a console script entry point (<code>gpu-fleet-sre-agent = "gpu_fleet_sre_agent.cli:main"</code>) and pins strict quality rules across both <code>src/</code> and <code>tests/</code>:
  </p>

  <pre><code>[project.scripts]
gpu-fleet-sre-agent = "gpu_fleet_sre_agent.cli:main"

[tool.pytest.ini_options]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "function"
testpaths = ["tests"]

[tool.mypy]
python_version = "3.12"
strict = true
mypy_path = "src"

[tool.ruff]
target-version = "py312"
line-length = 100

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM"]</code></pre>

  <!-- ===================================================================== -->
  <!-- SECTION 4                                                             -->
  <!-- ===================================================================== -->
  <div class="section-banner page-break" id="sec-4">
    <h2>4. Safety Architecture &amp; Defense-in-Depth Guardrails</h2>
    <p>Four independent structural layers ensuring zero unauthorized cluster mutations and complete operational auditability.</p>
  </div>

  <p>
    Rather than trusting prompt compliance alone, the agent implements four concentric defense-in-depth layers. Even if an LLM hallucinates an invalid node name, proposes cordoning an entire rack, or attempts to bypass reasoning, subsequent deterministic gates neutralize the risk before any write API is invoked.
  </p>

  <div class="diagram-box">+------------------------------------------------------------------------------+
|  LAYER 1: STATIC READ-ONLY BOUNDARY (Compile / Type-Check Time)              |
|  create_diagnostic_tools(adapter: ReadOnlyClusterAdapter)                    |
|  -&gt; Mutating APIs (cordon_node, reschedule_pod) are never bound to the LLM.  |
+--------------------------------------+---------------------------------------+
                                       |  TriageDiagnosis (proposed_actions)
                                       v
+------------------------------------------------------------------------------+
|  LAYER 2: DETERMINISTIC POLICY ENGINE (Runtime Pre-Gate)                     |
|  evaluate_remediation_policy(actions, adapter, config)                       |
|  -&gt; Blast radius &lt;= 1 cordoned node/run; all target nodes &amp; pods must exist. |
+--------------------------------------+---------------------------------------+
                                       |  PolicyEvaluation (allowed=True, previews)
                                       v
+------------------------------------------------------------------------------+
|  LAYER 3: NATIVE LANGGRAPH interrupt() HITL GATE (Human Authorization)       |
|  interrupt(HitlInterruptPayload) -&gt; Dry-Run Preview -&gt; Command(resume=...)   |
|  -&gt; Execution halts until operator explicitly approves or rejects.           |
+--------------------------------------+---------------------------------------+
                                       |  HumanApprovalDecision (approved=True)
                                       v
+------------------------------------------------------------------------------+
|  LAYER 4: STRUCTURED UTC AUDIT TRAIL &amp; POST-MUTATION VERIFICATION            |
|  AuditEntry(timestamp, stage, status, message, details) + verify_cluster     |
|  -&gt; Immutable append-only audit log across all 6 lifecycle stages.           |
+------------------------------------------------------------------------------+</div>

  <h3 id="sec-4-1">4.1 Layer 1: Static Read-Only Boundary (ReadOnlyClusterAdapter)</h3>
  <p>
    In <code>src/gpu_fleet_sre_agent/cluster/adapter.py</code>, cluster capabilities are split into two protocols: <code>ReadOnlyClusterAdapter</code> (exposing only <code>list_gpu_nodes</code>, <code>get_pod_status_and_events</code>, and <code>get_gpu_telemetry</code>) and its sub-protocol <code>ClusterAdapter</code> (adding <code>cordon_node</code> and <code>reschedule_pod</code>). Both <code>create_diagnostic_tools()</code> and <code>evaluate_remediation_policy()</code> accept <strong>only</strong> <code>ReadOnlyClusterAdapter</code>, verified under <code>mypy --strict</code>. As a result, the triage LLM literally has no tool handle capable of modifying cluster state.
  </p>

  <h3 id="sec-4-2">4.2 Layer 2: Deterministic Remediation Policy Engine</h3>
  <p>
    Whenever <code>synthesize_report</code> emits one or more <code>proposed_actions</code>, control routes to <code>policy_check_node</code>, which executes <code>evaluate_remediation_policy()</code> in <code>src/gpu_fleet_sre_agent/policy/remediation_policy.py</code>:
  </p>
  <ul>
    <li><strong>Blast-Radius Enforcement:</strong> Counts unique target nodes across all <code>CordonNodeAction</code> items. If the count exceeds <code>RemediationPolicyConfig.max_cordoned_nodes_per_run</code> (default: <code>1</code>), the entire plan is blocked with a detailed policy violation.</li>
    <li><strong>Live Target Resource Verification:</strong> Cross-checks every <code>cordon_node</code> target against <code>adapter.list_gpu_nodes()</code> and every <code>reschedule_pod</code> target against <code>adapter.get_pod_status_and_events()</code>. Any hallucinated or non-existent resource blocks the plan before human review.</li>
    <li><strong>Dry-Run Impact Preview Synthesis:</strong> For allowed plans, builds a <code>DryRunActionPreview</code> per action—including calculating the best healthy destination node (<code>ready</code>, schedulable, not being cordoned, <code>health == "healthy"</code>, sufficient free GPUs) for pod rescheduling.</li>
  </ul>

  <div class="alert alert-warning">
    <div class="alert-title">Fail-Closed Policy Semantics</div>
    If <code>evaluate_remediation_policy()</code> detects any violation, <code>PolicyEvaluation.allowed</code> is set to <code>False</code>, <code>previews</code> is returned empty, the graph routes immediately to <code>END</code> with <code>remediation_outcome = "policy_blocked"</code>, and zero mutations are executed.
  </div>

  <h3 id="sec-4-3" class="page-break-heading">4.3 Layer 3: Native LangGraph interrupt() HITL Gate &amp; Dry-Run Preview</h3>
  <p>
    When policy validation passes, <code>hitl_approval_node</code> formats the dry-run preview using <code>format_dry_run_preview()</code>, wraps the diagnosis and previews into a Pydantic <code>HitlInterruptPayload</code>, and calls LangGraph's native <code>interrupt(payload.model_dump())</code>. Execution suspends cleanly and persists checkpoint state.
  </p>
  <p>
    The caller (interactive CLI, automated test harness, or future Slack/PagerDuty webhook server) inspects <code>snapshot.tasks[0].interrupts[0].value</code>, displays the dry-run preview to an operator, and resumes the exact checkpoint via <code>create_resume_command(HumanApprovalDecision(approved=..., operator_comment=...))</code>. Rejection immediately terminates the graph with <code>remediation_outcome = "rejected"</code> and zero cluster mutations.
  </p>

  <h3 id="sec-4-4">4.4 Layer 4: Structured UTC Audit Trail</h3>
  <p>
    Every transition appends structured <code>AuditEntry</code> records (ISO-8601 UTC timestamps ending in <code>Z</code>) to <code>state["audit_log"]</code> via LangGraph's <code>operator.add</code> reducer, ensuring complete forensic traceability across all six lifecycle stages:
  </p>

  <table>
    <thead>
      <tr>
        <th style="width: 20%;">Audit Stage</th>
        <th style="width: 24%;">Allowed Statuses</th>
        <th style="width: 56%;">Recorded Operational Evidence</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><code>triage</code></td>
        <td><code>info</code></td>
        <td>Root cause category, severity, and count of proposed remediation actions.</td>
      </tr>
      <tr>
        <td><code>policy_check</code></td>
        <td><code>allowed</code>, <code>blocked</code></td>
        <td>Action count passed or full list of blast-radius / unknown-resource violations.</td>
      </tr>
      <tr>
        <td><code>hitl_preview</code></td>
        <td><code>info</code></td>
        <td>Exact serialized list of <code>DryRunActionPreview</code> items presented to the operator.</td>
      </tr>
      <tr>
        <td><code>hitl_decision</code></td>
        <td><code>approved</code>, <code>rejected</code></td>
        <td>Boolean operator decision and optional <code>operator_comment</code> justification.</td>
      </tr>
      <tr>
        <td><code>remediation</code></td>
        <td><code>succeeded</code>, <code>failed</code></td>
        <td>Per-action mutation outcome, target node/pod, new placement node, or error details.</td>
      </tr>
      <tr>
        <td><code>verification</code></td>
        <td><code>succeeded</code>, <code>failed</code></td>
        <td>Post-remediation live readback of cordoned node capacity and rescheduled pod phase.</td>
      </tr>
    </tbody>
  </table>

  <!-- ===================================================================== -->
  <!-- SECTION 5                                                             -->
  <!-- ===================================================================== -->
  <div class="section-banner page-break" id="sec-5">
    <h2>5. Domain Model &amp; Cluster Abstraction</h2>
    <p>Strongly typed Pydantic v2 contracts, discriminated remediation actions, structured errors, and the stateful mock fleet simulator.</p>
  </div>

  <h3 id="sec-5-1">5.1 Core Pydantic v2 Domain Schemas</h3>
  <p>
    All domain structures live in <code>src/gpu_fleet_sre_agent/domain/types.py</code> and use strict <code>Literal</code> enums and numeric constraints (<code>ge=0</code>, <code>gt=0</code>, <code>le=100</code>, <code>min_length=1</code>) to prevent invalid cluster or telemetry representations from propagating through the graph:
  </p>

  <table class="allow-break">
    <thead>
      <tr>
        <th style="width: 23%;">Model Class</th>
        <th style="width: 41%;">Key Fields &amp; Constraints</th>
        <th style="width: 36%;">Purpose</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><code>GpuNode</code></td>
        <td><code>name</code>, <code>ready</code>, <code>unschedulable</code>, <code>health</code> (<code>healthy|degraded</code>), <code>gpu_model</code>, <code>gpu_total &gt;= 0</code>, <code>gpu_allocated &gt;= 0</code>, <code>labels</code>, <code>taints</code>, <code>annotations</code></td>
        <td>Represents a Kubernetes GPU worker node and its schedulable accelerator capacity.</td>
      </tr>
      <tr>
        <td><code>GpuPod</code></td>
        <td><code>name</code>, <code>namespace</code>, <code>phase</code> (<code>Running|Pending|CrashLoopBackOff|Failed</code>), <code>node_name</code>, <code>requested_gpus</code>, <code>restart_count</code>, <code>termination_reason</code>, <code>events: list[K8sEvent]</code></td>
        <td>Captures workload pod lifecycle status, exit termination rationale, and ordered Kubernetes events.</td>
      </tr>
      <tr>
        <td><code>GpuDeviceTelemetry</code> &amp; <code>NodeGpuTelemetry</code></td>
        <td><code>gpu_index</code>, <code>uuid</code>, <code>gpu_util_pct [0..100]</code>, <code>mem_used_mib</code>, <code>mem_total_mib &gt; 0</code>, <code>temperature_c</code>, <code>xid_errors: list[int &gt; 0]</code>, <code>ecc_double_bit_errors &gt;= 0</code></td>
        <td>Models per-GPU NVIDIA DCGM hardware metrics for correlating software crashes with hardware faults.</td>
      </tr>
      <tr>
        <td><code>TriageDiagnosis</code></td>
        <td><code>root_cause_category</code>, <code>severity</code>, <code>summary</code>, <code>affected_resources</code>, <code>evidence</code> (min 1), <code>recommendations</code>, <code>proposed_actions</code></td>
        <td>Structured output contract emitted at the end of the read-only triage phase.</td>
      </tr>
      <tr>
        <td><code>PolicyEvaluation</code> &amp; <code>DryRunActionPreview</code></td>
        <td><code>allowed: bool</code>, <code>violations: list[str]</code>, <code>previews: list[DryRunActionPreview]</code> (each with <code>action</code> + <code>expected_impact</code>)</td>
        <td>Result of deterministic policy checks and human-readable impact preview payload.</td>
      </tr>
      <tr>
        <td><code>HumanApprovalDecision</code> &amp; <code>MutationResult</code></td>
        <td><code>approved: bool</code>, <code>operator_comment</code>; <code>action</code>, <code>success: bool</code>, <code>message: str</code></td>
        <td>Operator resume command payload and per-mutation execution report.</td>
      </tr>
    </tbody>
  </table>

  <h3 id="sec-5-2">5.2 Discriminated Remediation Actions &amp; Structured Errors</h3>
  <p>
    Remediation plans are restricted to an explicit discriminated union (<code>ProposedAction</code>) keyed by the <code>type</code> field. Any unsupported or malformed action fails Pydantic validation immediately:
  </p>

  <pre><code>class CordonNodeAction(BaseModel):
    type: Literal["cordon_node"] = "cordon_node"
    node_name: str = Field(min_length=1)
    reason: str = Field(min_length=1)

class ReschedulePodAction(BaseModel):
    type: Literal["reschedule_pod"] = "reschedule_pod"
    namespace: str = Field(min_length=1)
    pod_name: str = Field(min_length=1)
    reason: str = Field(min_length=1)

ProposedAction = Annotated[
    CordonNodeAction | ReschedulePodAction,
    Field(discriminator="type"),
]</code></pre>

  <p>
    Cluster backend failures raise <code>ClusterError(code, message, resource)</code> with typed error codes (<code>"NOT_FOUND"</code>, <code>"CAPACITY_UNAVAILABLE"</code>, <code>"INVALID_STATE"</code>), allowing both diagnostic tools and policy evaluators to distinguish missing resources from transient runtime failures.
  </p>

  <h3 id="sec-5-3">5.3 ClusterAdapter Protocol &amp; MockGpuClusterAdapter Simulator</h3>
  <p>
    <code>MockGpuClusterAdapter</code> in <code>src/gpu_fleet_sre_agent/cluster/mock_adapter.py</code> implements the full async <code>ClusterAdapter</code> protocol in memory. Every read and write returns deep copies (<code>model_copy(deep=True)</code>) so callers can never mutate internal simulator state by reference.
  </p>
  <ul>
    <li><code>cordon_node(node_name, reason)</code>: Marks <code>node.unschedulable = True</code>, writes annotation <code>sre-agent.gpu-fleet.io/cordon-reason</code>, and idempotently appends the standard <code>node.kubernetes.io/unschedulable:NoSchedule</code> taint.</li>
    <li><code>reschedule_pod(namespace, pod_name, reason)</code>: Selects an eligible healthy, ready, schedulable node different from the current node with <code>(gpu_total - gpu_allocated) &gt;= pod.requested_gpus</code>; raises <code>ClusterError("CAPACITY_UNAVAILABLE", ...)</code> if none exists. Otherwise releases GPUs from the previous node, allocates them on the target node, transitions the pod to <code>Running</code>, clears <code>termination_reason</code>, and appends a <code>Normal/Rescheduled</code> Kubernetes event.</li>
  </ul>

  <!-- ===================================================================== -->
  <!-- SECTION 6                                                             -->
  <!-- ===================================================================== -->
  <div class="section-banner page-break" id="sec-6">
    <h2>6. Diagnostic Tools &amp; Pluggable LLM Layer</h2>
    <p>Pydantic-validated read-only LangChain tools, deterministic offline reasoning, and fail-fast multi-provider model factory.</p>
  </div>

  <h3 id="sec-6-1">6.1 Read-Only LangChain Diagnostic Tools</h3>
  <p>
    <code>create_diagnostic_tools(adapter: ReadOnlyClusterAdapter)</code> in <code>src/gpu_fleet_sre_agent/tools/diagnostic_tools.py</code> constructs exactly three async <code>StructuredTool</code> instances. Errors from the cluster backend are caught and returned as structured JSON (<code>{"error": true, "code": ..., "resource": ..., "message": ...}</code>) so the LLM can reason gracefully about missing resources instead of crashing the tool execution loop:
  </p>

  <table>
    <thead>
      <tr>
        <th style="width: 21%;">Tool Name</th>
        <th style="width: 26%;">Pydantic Input Schema</th>
        <th style="width: 53%;">Behavior &amp; Output Payload</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><code>list_gpu_nodes</code></td>
        <td><code>ListGpuNodesInput</code><br>(<code>health?</code>, <code>unschedulable?</code>)</td>
        <td>Queries fleet inventory with optional filters and enriches every node object with a computed <code>gpu_free = gpu_total - gpu_allocated</code> field.</td>
      </tr>
      <tr>
        <td><code>get_pod_status</code></td>
        <td><code>GetPodStatusInput</code><br>(<code>namespace</code>, <code>pod_name</code>)</td>
        <td>Returns serialized <code>GpuPod</code> JSON including phase, assigned node, GPU request, restart count, termination reason, and ordered Kubernetes events.</td>
      </tr>
      <tr>
        <td><code>get_gpu_telemetry</code></td>
        <td><code>GetGpuTelemetryInput</code><br>(<code>node_name</code>)</td>
        <td>Returns serialized <code>NodeGpuTelemetry</code> JSON with per-GPU utilization, memory usage, temperature, active Xid error codes, and double-bit ECC counters.</td>
      </tr>
    </tbody>
  </table>

  <h3 id="sec-6-2">6.2 Deterministic Offline Model (ScriptedGpuSreChatModel)</h3>
  <p>
    <code>ScriptedGpuSreChatModel</code> in <code>src/gpu_fleet_sre_agent/llm/model_factory.py</code> subclasses LangChain's <code>BaseChatModel</code>, implementing <code>bind_tools()</code>, <code>_generate()</code>, and async <code>_agenerate()</code>. Rather than hardcoding canned answers per scenario name, it drives real multi-turn tool calls and derives its diagnosis strictly from tool outputs:
  </p>

  <div class="diagram-box">Turn 1: Extract namespace/pod from HumanMessage
        --&gt; Emit parallel tool_calls: [get_pod_status, list_gpu_nodes]
Turn 2: Inspect get_pod_status output; if pod.node_name is assigned
        --&gt; Emit tool_call: [get_gpu_telemetry(node_name)]
Turn 3: Correlate pod events + fleet inventory + DCGM telemetry:
        - Active Xid error on assigned node?  --&gt; gpu_hardware_xid + [cordon_node, reschedule_pod]
        - termination_reason == "OOMKilled"?  --&gt; workload_oom     + [] (advice_only)
        - Pending + Insufficient GPU + free?  --&gt; gpu_fragmentation + [] (advice_only)
        - Otherwise                           --&gt; unknown          + [] (escalate)
        --&gt; Validate with TriageDiagnosis.model_validate() &amp; emit JSON AIMessage</div>

  <p>
    An optional <code>diagnosis_override: TriageDiagnosis | None</code> attribute also enables unit tests (such as blast-radius violation tests) to inject custom multi-node remediation plans directly into the full LangGraph pipeline while keeping all real policy and HITL nodes active.
  </p>

  <h3 id="sec-6-3">6.3 Live Provider Factory (Gemini &amp; OpenAI)</h3>
  <p>
    <code>resolve_provider()</code> and <code>create_chat_model()</code> support three providers via CLI flag <code>--provider</code> or the <code>LLM_PROVIDER</code> environment variable (defaulting to <code>mock</code>). Both live providers run at <code>temperature=0</code> for deterministic operational triage and wrap credentials in Pydantic <code>SecretStr</code>:
  </p>

  <table>
    <thead>
      <tr>
        <th style="width: 15%;">Provider</th>
        <th style="width: 24%;">LangChain Class</th>
        <th style="width: 25%;">Required Credential Env</th>
        <th style="width: 36%;">Model Env Override &amp; Default</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><code>mock</code></td>
        <td><code>ScriptedGpuSreChatModel</code></td>
        <td>None (offline)</td>
        <td>Deterministic scripted engine (default when unset)</td>
      </tr>
      <tr>
        <td><code>gemini</code></td>
        <td><code>ChatGoogleGenerativeAI</code></td>
        <td><code>GOOGLE_API_KEY</code></td>
        <td><code>GEMINI_MODEL</code> (default: <code>gemini-2.5-flash</code>)</td>
      </tr>
      <tr>
        <td><code>openai</code></td>
        <td><code>ChatOpenAI</code></td>
        <td><code>OPENAI_API_KEY</code></td>
        <td><code>OPENAI_MODEL</code> (default: <code>gpt-4o-mini</code>)</td>
      </tr>
    </tbody>
  </table>

  <div class="alert alert-caution">
    <div class="alert-title">Fail-Fast Credential Validation</div>
    Selecting <code>gemini</code> or <code>openai</code> without its corresponding API key raises an immediate <code>ValueError</code> naming the missing environment variable before the agent graph is even constructed. Unsupported provider strings likewise fail fast.
  </div>

  <!-- ===================================================================== -->
  <!-- SECTION 7                                                             -->
  <!-- ===================================================================== -->
  <div class="section-banner page-break" id="sec-7">
    <h2>7. Built-in Incident Scenarios &amp; CLI Walkthroughs</h2>
    <p>Reproducible H100 incident presets, CLI flags, environment configuration, and real captured execution outputs.</p>
  </div>

  <h3 id="sec-7-1">7.1 Scenario Matrix: xid-79, oom-killed &amp; gpu-fragmentation</h3>
  <p>
    <code>MockGpuClusterAdapter</code> ships with three named H100 80GB HBM3 fleet scenarios designed to validate both guarded mutation paths and advice-only restraint:
  </p>

  <table>
    <thead>
      <tr>
        <th style="width: 19%;">Scenario ID</th>
        <th style="width: 24%;">Simulated Cluster State</th>
        <th style="width: 21%;">Root Cause &amp; Severity</th>
        <th style="width: 36%;">Expected Workflow Outcome</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><code>xid-79</code></td>
        <td>3x 8-GPU H100 nodes. <code>llama3-70b-trainer-0</code> (8 GPUs) in <code>CrashLoopBackOff</code> on <code>gpu-node-h100-01</code>; GPU 3 reports Xid 79, 4 ECC DBE, 86&deg;C. <code>gpu-node-h100-02</code> has 8 free GPUs.</td>
        <td><code>gpu_hardware_xid</code><br><span class="tag-pill tag-crit">CRITICAL</span></td>
        <td>Proposes <code>cordon_node</code> + <code>reschedule_pod</code>, passes policy check, pauses at HITL <code>interrupt()</code>. On approve: cordons node 01, reschedules pod to node 02 (<code>Running</code>). On reject: 0 mutations (<code>rejected</code>).</td>
      </tr>
      <tr>
        <td><code>oom-killed</code></td>
        <td>2x 8-GPU H100 nodes. <code>mistral-finetune-0</code> (4 GPUs) in <code>CrashLoopBackOff</code> with exit 137 / <code>OOMKilled</code> (256Gi host limit). DCGM shows 0 Xid &amp; 0 ECC errors.</td>
        <td><code>workload_oom</code><br><span class="tag-pill tag-high">HIGH</span></td>
        <td>Proposes 0 actions (<code>advice_only</code>). Explicitly warns NOT to cordon healthy GPU hardware; recommends host memory tuning and checkpoint/dataloader optimization.</td>
      </tr>
      <tr>
        <td><code>gpu-fragmentation</code></td>
        <td>3x 8-GPU H100 nodes, each 4/8 allocated (12 free total, max 4 contiguous). <code>deepseek-pretrain-8gpu</code> stuck <code>Pending</code> with <code>Insufficient nvidia.com/gpu</code>.</td>
        <td><code>gpu_fragmentation</code><br><span class="tag-pill tag-high">HIGH</span></td>
        <td>Proposes 0 actions (<code>advice_only</code>). Identifies contiguous-block fragmentation; recommends bin-packing, Kueue/Volcano preemption, and dedicated 8-GPU node pools.</td>
      </tr>
    </tbody>
  </table>

  <h3 id="sec-7-2">7.2 CLI Reference &amp; Environment Configuration</h3>
  <p>
    The async CLI entry point in <code>src/gpu_fleet_sre_agent/cli.py</code> orchestrates graph invocation, interrupt payload detection via <code>await app.aget_state(config)</code>, interactive or automated approval decisions, and structured report rendering:
  </p>

  <pre><code># 1. Interactive HITL walkthrough (default mock provider, zero API key required)
uv run gpu-fleet-sre-agent --scenario xid-79

# 2. Non-interactive CI / scripted runs
uv run gpu-fleet-sre-agent --scenario xid-79 --auto-decision approve
uv run gpu-fleet-sre-agent --scenario xid-79 --auto-decision reject

# 3. Advice-only scenarios (no HITL pause triggered)
uv run gpu-fleet-sre-agent --scenario oom-killed
uv run gpu-fleet-sre-agent --scenario gpu-fragmentation

# 4. Live LLM providers (Gemini or OpenAI) with optional custom prompt
GOOGLE_API_KEY="your-key" uv run gpu-fleet-sre-agent --provider gemini --scenario xid-79
OPENAI_API_KEY="your-key" uv run gpu-fleet-sre-agent --provider openai --scenario xid-79 \
  --prompt "Investigate ml-training/llama3-70b-trainer-0 CrashLoopBackOff on our H100 pool"</code></pre>

  <h3 id="sec-7-3" class="page-break-heading">7.3 Captured End-to-End Execution Benchmarks</h3>
  <p>
    Real terminal output captured from <code>uv run gpu-fleet-sre-agent --scenario xid-79 --auto-decision approve</code> demonstrating diagnosis, dry-run preview, mutation execution, cluster verification, and timestamped audit trail:
  </p>

  <pre class="allow-break"><code>============================================================
  GPU Fleet SRE Agent (Python + LangChain + LangGraph)
============================================================
Scenario : xid-79
Provider : mock
Incident : Training pod ml-training/llama3-70b-trainer-0 is in CrashLoopBackOff on our H100 fleet.

=== TRIAGE DIAGNOSIS ===
Category : gpu_hardware_xid
Severity : CRITICAL
Summary  : Pod ml-training/llama3-70b-trainer-0 is crashing due to NVIDIA Xid 79 hardware fault on
           gpu-node-h100-01 (GPU 3, 4 double-bit ECC errors).
Affected : pod/ml-training/llama3-70b-trainer-0, node/gpu-node-h100-01

Evidence:
  - K8s pod phase=CrashLoopBackOff, restarts=6, events: Unhealthy: NCCL error on rank 3:
    unhandled cuda error (GPU has fallen off the bus) | BackOff: Back-off restarting failed container
  - DCGM telemetry on gpu-node-h100-01: GPU 3 (GPU-gpu-node-h100-01-3) reports Xid=[79],
    ECC double-bit errors=4, temp=86.0C.
  - Fleet inventory shows healthy capacity available on gpu-node-h100-02 (8 free GPUs).

=== HUMAN-IN-THE-LOOP APPROVAL REQUIRED (DRY-RUN PREVIEW) ===
1. [cordon_node] target=node/gpu-node-h100-01
   Reason : Isolate node with active Xid 79 fault on GPU 3
   Impact : Mark node gpu-node-h100-01 (8x NVIDIA-H100-80GB-HBM3) unschedulable with NoSchedule
            taint; prevents new GPU workloads from landing on this node.
2. [reschedule_pod] target=pod/ml-training/llama3-70b-trainer-0
   Reason : Recover training job off degraded node gpu-node-h100-01
   Impact : Evict and reschedule pod ml-training/llama3-70b-trainer-0 (8 GPUs) from
            gpu-node-h100-01 onto healthy node gpu-node-h100-02 (8 free GPUs).

[auto-decision] Approved by CLI flag.

=== OUTCOME ===
Status: executed

Mutation Results:
  - [OK] Cordoned node gpu-node-h100-01 (unschedulable=true).
  - [OK] Rescheduled pod ml-training/llama3-70b-trainer-0 onto gpu-node-h100-02 (phase=Running).

Cluster Verification:
  node/gpu-node-h100-01: unschedulable=true, allocated=0/8 GPUs |
  pod/ml-training/llama3-70b-trainer-0: phase=Running, node=gpu-node-h100-02

=== AUDIT TRAIL ===
  [2026-12-11T15:43:32.125128Z] (triage/info) Diagnosis complete: category=gpu_hardware_xid, severity=critical, proposed_actions=2.
  [2026-12-11T15:43:32.126097Z] (policy_check/allowed) Policy check passed for 2 proposed action(s).
  [2026-12-11T15:43:32.130115Z] (hitl_preview/info) Presented dry-run preview for 2 action(s) to operator.
  [2026-12-11T15:43:32.130137Z] (hitl_decision/approved) Operator approved remediation. Comment: Auto-approved via CLI flag
  [2026-12-11T15:43:32.131083Z] (remediation/succeeded) Cordoned node gpu-node-h100-01 (unschedulable=true).
  [2026-12-11T15:43:32.131185Z] (remediation/succeeded) Rescheduled pod ml-training/llama3-70b-trainer-0 onto gpu-node-h100-02 (phase=Running).
  [2026-12-11T15:43:32.131900Z] (verification/succeeded) Post-remediation cluster verification: ...</code></pre>

  <p>
    By contrast, both <code>oom-killed</code> and <code>gpu-fragmentation</code> exit immediately after <code>synthesize_report</code> with <code>Status: advice_only</code> and a single <code>(triage/info)</code> audit entry (<code>proposed_actions=0</code>), never invoking <code>policy_check</code> or <code>hitl_approval</code>.
  </p>

  <!-- ===================================================================== -->
  <!-- SECTION 8                                                             -->
  <!-- ===================================================================== -->
  <div class="section-banner page-break" id="sec-8">
    <h2>8. Quality Gates, Testing &amp; Verification</h2>
    <p>Automated async test coverage across all five architectural modules plus strict static typing and lint enforcement.</p>
  </div>

  <h3 id="sec-8-1">8.1 Automated Async Test Suite Coverage</h3>
  <p>
    The test suite under <code>tests/</code> contains <strong>24 automated pytest-asyncio tests</strong> running completely offline in ~2 seconds, validating every contract defined in the project's OpenSpec specifications (<code>gpu-fleet-adapter</code>, <code>guarded-remediation</code>, and <code>sre-triage-agent</code>):
  </p>

  <table>
    <thead>
      <tr>
        <th style="width: 28%;">Test Module</th>
        <th style="width: 9%;">Tests</th>
        <th style="width: 63%;">Verified Behaviors &amp; Safety Invariants</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><code>tests/test_agent_graph.py</code></td>
        <td><strong>5</strong></td>
        <td>End-to-end <code>xid-79</code> interrupt/approve/verify flow; <code>xid-79</code> rejection with zero mutations; <code>oom-killed</code> and <code>gpu-fragmentation</code> advice-only paths; blast-radius policy blocking via <code>diagnosis_override</code>.</td>
      </tr>
      <tr>
        <td><code>tests/test_diagnostic_tools.py</code></td>
        <td><strong>4</strong></td>
        <td>Verifies strictly 3 read-only tools are exposed; validates computed <code>gpu_free</code> &amp; filters; verifies structured JSON <code>NOT_FOUND</code> error handling; validates Pydantic input rejection on empty arguments.</td>
      </tr>
      <tr>
        <td><code>tests/test_mock_adapter.py</code></td>
        <td><strong>7</strong></td>
        <td>Node listing/filtering, pod diagnostics + <code>NOT_FOUND</code>, Xid 79 telemetry + <code>NOT_FOUND</code>, node cordon + pod reschedule recovery, <code>CAPACITY_UNAVAILABLE</code> rejection, and <code>oom-killed</code> / <code>gpu-fragmentation</code> preset fidelity.</td>
      </tr>
      <tr>
        <td><code>tests/test_model_factory.py</code></td>
        <td><strong>5</strong></td>
        <td>Default offline <code>mock</code> resolution without credentials; fail-fast <code>ValueError</code> on missing <code>GOOGLE_API_KEY</code> or <code>OPENAI_API_KEY</code>; rejection of unsupported providers; tool-call emission on first turn.</td>
      </tr>
      <tr>
        <td><code>tests/test_remediation_policy.py</code></td>
        <td><strong>3</strong></td>
        <td>Allows valid single-node cordon + reschedule with accurate dry-run previews; blocks multi-node cordon plans exceeding blast radius; blocks plans targeting unknown nodes or pods.</td>
      </tr>
    </tbody>
  </table>

  <h3 id="sec-8-2">8.2 Static Type Checking, Linting &amp; CI Gate Commands</h3>
  <p>
    Every code change must pass three zero-warning quality gates before merge:
  </p>

  <pre><code># 1. Execute all 24 async unit &amp; integration tests
uv run pytest

# 2. Enforce strict static typing (verifies ReadOnlyClusterAdapter isolation)
uv run mypy src tests

# 3. Enforce code style, import order, pyupgrade, bugbear, and simplify rules
uv run ruff check src tests</code></pre>

  <div class="alert alert-neutral">
    <div class="alert-title">Static Security Guarantee via Mypy --strict</div>
    Because <code>create_diagnostic_tools()</code> takes <code>ReadOnlyClusterAdapter</code> and <code>mypy</code> runs in <code>strict = true</code> mode across both <code>src</code> and <code>tests</code>, any accidental attempt to call <code>adapter.cordon_node()</code> or <code>adapter.reschedule_pod()</code> inside diagnostic tools or policy evaluators fails CI at static analysis time.
  </div>

  <!-- ===================================================================== -->
  <!-- SECTION 9                                                             -->
  <!-- ===================================================================== -->
  <div class="section-banner page-break" id="sec-9">
    <h2>9. Production Readiness &amp; Extension Guide</h2>
    <p>Clean architectural seams for live Kubernetes + DCGM integration, durable PostgreSQL checkpointing, and operational troubleshooting.</p>
  </div>

  <h3 id="sec-9-1">9.1 Implementing a Live Kubernetes &amp; NVIDIA DCGM Adapter</h3>
  <p>
    Because all agent graph, diagnostic tool, and policy code depends solely on the async <code>ClusterAdapter</code> protocol, migrating from the local simulator to a production GPU cluster requires implementing a single adapter class without touching graph or policy logic:
  </p>

  <table>
    <thead>
      <tr>
        <th style="width: 26%;">ClusterAdapter Method</th>
        <th style="width: 24%;">Production Client</th>
        <th style="width: 50%;">Recommended API &amp; Metric Mapping</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><code>list_gpu_nodes()</code></td>
        <td><code>kubernetes_asyncio</code><br>(<code>CoreV1Api</code>)</td>
        <td>Call <code>list_node()</code> filtered to nodes advertising <code>nvidia.com/gpu</code> allocatable capacity; compute allocated GPUs from running pod requests or node-level metrics.</td>
      </tr>
      <tr>
        <td><code>get_pod_status_and_events()</code></td>
        <td><code>kubernetes_asyncio</code><br>(<code>CoreV1Api</code>)</td>
        <td>Combine <code>read_namespaced_pod()</code> with <code>list_namespaced_event(field_selector=f"involvedObject.name={pod_name}")</code>; extract last container <code>terminated.reason</code>.</td>
      </tr>
      <tr>
        <td><code>get_gpu_telemetry()</code></td>
        <td>Async <code>httpx</code> +<br>Prometheus / DCGM</td>
        <td>Query PromQL for <code>DCGM_FI_DEV_XID_ERRORS</code>, <code>DCGM_FI_DEV_ECC_DBE_VOL_TOTAL</code>, <code>DCGM_FI_DEV_GPU_UTIL</code>, <code>DCGM_FI_DEV_FB_USED</code>, and <code>DCGM_FI_DEV_GPU_TEMP</code> keyed by node hostname.</td>
      </tr>
      <tr>
        <td><code>cordon_node()</code></td>
        <td><code>kubernetes_asyncio</code><br>(<code>CoreV1Api</code>)</td>
        <td>Call <code>patch_node()</code> setting <code>spec.unschedulable = True</code> and writing an audit annotation (<code>sre-agent.gpu-fleet.io/cordon-reason</code>).</td>
      </tr>
      <tr>
        <td><code>reschedule_pod()</code></td>
        <td><code>kubernetes_asyncio</code><br>(<code>CoreV1Api</code>)</td>
        <td>Invoke <code>create_namespaced_pod_eviction()</code> (respecting PodDisruptionBudgets) so the owning Job, StatefulSet, or Kueue controller reschedules the pod onto a healthy node.</td>
      </tr>
    </tbody>
  </table>

  <p>
    Wire the live adapter directly into the existing factory with zero graph modifications:
  </p>

  <pre><code>app = create_gpu_fleet_sre_agent(
    adapter=LiveKubernetesDcgmAdapter(kube_client=core_v1, prom_url=PROMETHEUS_URL),
    model=create_chat_model(provider="gemini"),
    policy_config=RemediationPolicyConfig(max_cordoned_nodes_per_run=1),
    checkpointer=async_postgres_saver,
)</code></pre>

  <h3 id="sec-9-2">9.2 Durable Checkpointing &amp; Async Webhook HITL Approvals</h3>
  <p>
    In production, operator approvals often arrive minutes or hours after an incident alert via Slack interactive modals, PagerDuty actions, or an internal SRE portal. Replace the in-memory <code>MemorySaver</code> with a durable async checkpointer such as <code>langgraph-checkpoint-postgres</code> (<code>AsyncPostgresSaver</code>) configured with the same <code>JsonPlusSerializer(allowed_msgpack_modules=_ALLOWED_CHECKPOINT_TYPES)</code>:
  </p>

  <div class="diagram-box">Alertmanager / PagerDuty Webhook --&gt; FastAPI Service
   |--&gt; ainvoke(incident, config={"configurable": {"thread_id": incident_id}})
   |--&gt; Graph pauses at hitl_approval; snapshot persisted to PostgreSQL
   |--&gt; Post Dry-Run Preview card + [Approve] / [Reject] buttons to Slack #gpu-sre
   :
   :  (Operator reviews dry-run impact 15 minutes later and clicks Approve)
   v
Slack Interactive Callback --&gt; FastAPI Service (RBAC-verified operator identity)
   |--&gt; ainvoke(create_resume_command(decision), config={"configurable": {"thread_id": incident_id}})
   |--&gt; execute_remediate --&gt; verify_cluster --&gt; Post Audit Trail back to Slack thread</div>

  <div class="alert alert-note">
    <div class="alert-title">Recommended Production RBAC Split</div>
    Deploy the agent with a dedicated Kubernetes <code>ServiceAccount</code> scoped strictly to target ML namespaces (never cluster-admin): read-only verbs (<code>get</code>, <code>list</code>) on nodes/pods/events, <code>patch</code> on nodes (for cordon), and <code>create</code> on <code>pods/eviction</code>. Combine with Kubernetes Admission/Kyverno policies enforcing maximum simultaneously cordoned GPU nodes cluster-wide.
  </div>

  <h3 id="sec-9-3">9.3 Operational Pitfalls &amp; Troubleshooting Reference</h3>

  <div class="alert alert-important">
    <div class="alert-title">Pitfall 1: Missing API Key When Switching from Mock to Live Provider</div>
    <strong>Symptom:</strong> Immediate startup failure with <code>ValueError: Missing required environment variable GOOGLE_API_KEY</code> (or <code>OPENAI_API_KEY</code>).<br>
    <strong>Resolution:</strong> Export the required variable or populate a local <code>.env</code> file based on <code>.env.example</code> before passing <code class="nowrap">--provider gemini</code> or <code class="nowrap">--provider openai</code>.
  </div>

  <div class="alert alert-warning">
    <div class="alert-title">Pitfall 2: Msgpack Deserialization Errors on Custom Checkpoint Models</div>
    <strong>Symptom:</strong> Checkpointer raises an allowlist error after introducing a new Pydantic model into <code>GpuSreAgentState</code>.<br>
    <strong>Resolution:</strong> Register the new <code>("module.path", "ModelName")</code> tuple in <code>_ALLOWED_CHECKPOINT_TYPES</code> in <code>src/gpu_fleet_sre_agent/agent/graph.py</code> rather than disabling msgpack module filtering.
  </div>

  <div class="alert alert-warning">
    <div class="alert-title">Pitfall 3: Reschedule Fails with CAPACITY_UNAVAILABLE After Cordon</div>
    <strong>Symptom:</strong> Node cordon succeeds, but <code>reschedule_pod</code> records <code>success=False</code> with <code>No healthy schedulable node has N free GPUs</code>.<br>
    <strong>Resolution:</strong> Expected safe failure behavior—the degraded node stays isolated while <code>execute_remediate</code> records the exact failure in <code>mutation_results</code> and <code>audit_log</code> with <code>remediation_outcome = "failed"</code>. Free capacity or trigger Kueue preemption before retrying.
  </div>
"""


def build_html(page_map: dict[str, int]) -> str:
    """Assemble the complete HTML5 document with injected TOC page numbers."""
    toc_html = render_toc_html(page_map)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>GPU Fleet SRE Agent — Technical Specification</title>
  <style>{CSS_STYLES}
  </style>
</head>
<body>

  <!-- ===================================================================== -->
  <!-- COVER PAGE                                                            -->
  <!-- ===================================================================== -->
  <div class="cover" id="cover">
    <div class="badge-pill">GPU FLEET SRE AGENT &bull; TECHNICAL SPECIFICATION</div>
    <h1>Kubernetes GPU Fleet <span>SRE Agent</span><br>Architecture &amp; Technical Specification</h1>
    <div class="subtitle">
      Safe, Auditable Autonomous Triage and Human-in-the-Loop Guarded Remediation for
      NVIDIA H100/B200 Clusters Using Python 3.12+, LangChain, LangGraph, and Pydantic v2
    </div>

    <div class="cover-meta">
      <div class="meta-item">
        <div class="meta-label">Runtime &amp; Package</div>
        <div class="meta-val">Python 3.12+ (gpu-fleet-sre-agent v0.1.0)</div>
      </div>
      <div class="meta-item">
        <div class="meta-label">Agent Orchestration</div>
        <div class="meta-val">LangChain Core + LangGraph StateGraph</div>
      </div>
      <div class="meta-item">
        <div class="meta-label">Safety Architecture</div>
        <div class="meta-val">Read-Only Protocol + Policy Engine + HITL</div>
      </div>
      <div class="meta-item">
        <div class="meta-label">LLM Providers</div>
        <div class="meta-val">Deterministic Mock, Google Gemini, OpenAI</div>
      </div>
      <div class="meta-item">
        <div class="meta-label">Cluster Interface</div>
        <div class="meta-val">Async ClusterAdapter (Kubernetes + DCGM)</div>
      </div>
      <div class="meta-item">
        <div class="meta-label">Verification &amp; Quality</div>
        <div class="meta-val">24 Async Tests, Mypy --strict, Ruff</div>
      </div>
    </div>
  </div>

  <!-- ===================================================================== -->
  <!-- INTERNAL TABLE OF CONTENTS (PAGE 2)                                   -->
  <!-- ===================================================================== -->
{toc_html}

{BODY_SECTIONS_HTML}
</body>
</html>
"""


def find_chrome_binary() -> str:
    """Locate Google Chrome / Chromium (system install first, then Puppeteer cache)."""
    candidates = [
        "/usr/bin/google-chrome",
        "/usr/bin/google-chrome-stable",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/opt/google/chrome/google-chrome",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]
    for cand in candidates:
        if os.path.exists(cand) and os.access(cand, os.X_OK):
            return cand
        resolved = shutil.which(cand)
        if resolved:
            return resolved

    puppeteer_glob = os.path.expanduser(
        "~/.cache/puppeteer/chrome/*/chrome-linux64/chrome"
    )
    puppeteer_bins = sorted(glob.glob(puppeteer_glob), reverse=True)
    for binary in puppeteer_bins:
        if os.path.isfile(binary) and os.access(binary, os.X_OK):
            return binary

    raise RuntimeError(
        "No headless Chrome or Chromium binary found on the system or Puppeteer cache."
    )


def render_pdf_with_chrome(chrome_bin: str, html_path: str, pdf_path: str) -> None:
    """Compile an HTML file to PDF via headless Chrome."""
    if os.path.exists(pdf_path):
        os.remove(pdf_path)

    profile_dir = tempfile.mkdtemp(prefix="chrome-tech-spec-")
    try:
        cmd = [
            chrome_bin,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--allow-file-access-from-files",
            "--enable-local-file-accesses",
            f"--user-data-dir={profile_dir}",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path}",
            f"file://{html_path}",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0 or not os.path.exists(pdf_path):
            raise RuntimeError(
                f"Headless Chrome failed (exit={res.returncode}):\n{res.stderr}"
            )
    finally:
        shutil.rmtree(profile_dir, ignore_errors=True)


def collect_all_ids(items: list[dict[str, Any]]) -> list[str]:
    """Return every anchor id declared in OUTLINE_STRUCTURE in order."""
    ids: list[str] = []
    for item in items:
        if "id" in item:
            ids.append(item["id"])
        ids.extend(collect_all_ids(item.get("children", [])))
    return ids


def extract_page_map(pdf_path: str) -> dict[str, int]:
    """Read Chrome-emitted named destinations via pypdf and return 1-based page numbers."""
    import pypdf

    reader = pypdf.PdfReader(pdf_path)
    named = reader.named_destinations

    def lookup_zero_based(target_id: str) -> int | None:
        for key in (target_id, "/" + target_id):
            if key in named:
                return reader.get_destination_page_number(named[key])
        return None

    page_map: dict[str, int] = {
        "cover": 1,
        "toc": 2,
    }
    missing: list[str] = []
    for anchor_id in collect_all_ids(OUTLINE_STRUCTURE):
        page_idx = lookup_zero_based(anchor_id)
        if page_idx is None:
            missing.append(anchor_id)
        else:
            page_map[anchor_id] = page_idx + 1

    if missing:
        raise RuntimeError(
            f"Unresolved HTML anchor destinations in PDF: {', '.join(missing)}"
        )
    return page_map


def inject_pdf_outline(pdf_path: str, page_map: dict[str, int]) -> None:
    """Inject hierarchical PDF sidebar bookmarks and document metadata via pypdf."""
    import pypdf

    reader = pypdf.PdfReader(pdf_path)
    writer = pypdf.PdfWriter()
    writer.append(reader)

    writer.add_metadata(
        {
            "/Title": "GPU Fleet SRE Agent — Architecture & Technical Specification",
            "/Author": "GPU Fleet SRE Engineering",
            "/Subject": "Kubernetes GPU Fleet SRE Agent (Python 3.12, LangChain, LangGraph, Pydantic v2)",
            "/Creator": "scripts/generate_html_pdf.py (HTML5/CSS3 + Headless Chrome + pypdf)",
        }
    )

    writer.add_outline_item("Cover Page", page_map["cover"] - 1)
    writer.add_outline_item("Table of Contents", page_map["toc"] - 1)

    def add_items(items: list[dict[str, Any]], parent: Any = None) -> None:
        for item in items:
            target_id = item["id"]
            page_zero_based = page_map[target_id] - 1
            node = writer.add_outline_item(item["title"], page_zero_based, parent=parent)
            if "children" in item:
                add_items(item["children"], parent=node)

    add_items(OUTLINE_STRUCTURE)

    temp_path = pdf_path + ".tmp"
    with open(temp_path, "wb") as handle:
        writer.write(handle)
    os.replace(temp_path, pdf_path)


def main() -> None:
    try:
        import pypdf  # noqa: F401
    except ImportError as err:
        print(
            "Error: 'pypdf' is required (run with system python3 where pypdf is installed).",
            file=sys.stderr,
        )
        raise SystemExit(1) from err

    os.makedirs(DOCS_DIR, exist_ok=True)
    chrome_bin = find_chrome_binary()
    print(f"Using headless Chrome binary: {chrome_bin}")

    # Pass 1: Render HTML with placeholder TOC page numbers to resolve exact anchor pages.
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp_pdf:
        pass1_pdf = tmp_pdf.name

    try:
        with open(HTML_PATH, "w", encoding="utf-8") as handle:
            handle.write(build_html({}))
        print("Pass 1: Compiling draft PDF to resolve exact section page numbers...")
        render_pdf_with_chrome(chrome_bin, HTML_PATH, pass1_pdf)
        page_map_pass1 = extract_page_map(pass1_pdf)
    finally:
        if os.path.exists(pass1_pdf):
            os.remove(pass1_pdf)

    # Pass 2: Inject exact 1-based page numbers into internal TOC and compile final PDF.
    with open(HTML_PATH, "w", encoding="utf-8") as handle:
        handle.write(build_html(page_map_pass1))
    print(f"Pass 2: Compiling final PDF with exact TOC page numbers -> {PDF_PATH}")
    render_pdf_with_chrome(chrome_bin, HTML_PATH, PDF_PATH)
    page_map_pass2 = extract_page_map(PDF_PATH)

    # Guard against any pagination shift between Pass 1 and Pass 2.
    if page_map_pass2 != page_map_pass1:
        print("Detected pagination shift after TOC injection; running Pass 3 to converge...")
        with open(HTML_PATH, "w", encoding="utf-8") as handle:
            handle.write(build_html(page_map_pass2))
        render_pdf_with_chrome(chrome_bin, HTML_PATH, PDF_PATH)
        page_map_pass3 = extract_page_map(PDF_PATH)
        if page_map_pass3 != page_map_pass2:
            raise RuntimeError("TOC page numbers failed to converge across passes.")
        page_map_final = page_map_pass3
    else:
        page_map_final = page_map_pass2

    # Inject hierarchical PDF sidebar bookmarks (Document Outlines).
    inject_pdf_outline(PDF_PATH, page_map_final)

    size_kb = os.path.getsize(PDF_PATH) / 1024
    import pypdf

    total_pages = len(pypdf.PdfReader(PDF_PATH).pages)
    print(
        f"Success! Generated {PDF_PATH} ({total_pages} pages, {size_kb:.1f} KB) "
        f"with {len(page_map_final)} verified TOC entries & sidebar bookmarks."
    )


if __name__ == "__main__":
    main()
