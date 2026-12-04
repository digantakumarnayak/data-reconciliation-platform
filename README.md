# Generic Data Reconciliation Platform

An enterprise-grade, AI-powered data reconciliation platform that performs intelligent, config-driven 2-way and 3-way data matching, discrepancy analysis, and automated remediation recommendations across heterogeneous source systems.

---

## 🎯 Overview

The **Data Reconciliation Platform** is a reusable, config-driven platform designed to reconcile financial transactions, ledger summaries, partner reports, inventory, and general ledger records across multiple data sources.

All business rules, matching strategies, and comparison definitions are specified in **declarative YAML configuration files** — enabling new client onboarding and novel dataset reconciliation without writing application code.

```
YAML Config / Auto-Discovery
         ↓
  Data Adapters (CSV, DB, API)
         ↓
  Multi-Agent Orchestrator
         ↓
  Matching Engine (Exact / Fuzzy / Numeric / Date / Semantic)
         ↓
  Discrepancy & Resolution Agents
         ↓
  Reconciliation Summary & Actionable Recommendations
```

---

## ✨ Key Capabilities

- **2-Way & 3-Way Reconciliation**: Seamlessly reconciles pairwise (e.g. Internal Ledger ↔ Bank Report) or three-way datasets (e.g. Core Banking ↔ Payment Gateway ↔ Settlement File).
- **AI-Powered Schema Auto-Discovery**: Automatically inspects header schemas and data samples, prompts an LLM (Ollama / Llama 3.2 / LiteLLM / Cloud LLMs) to infer optimal matching keys, comparison fields, and tolerances, and generates a ready-to-run YAML config.
- **Date-Bucketed Aggregation Reconciliation**: Automatically rolls up raw transaction feeds ($M:1$) by matching date/key (`daily_total`, `transaction_count`, `settled_amount`) when reconciling against summary reports.
- **Multi-Level Matching Strategies**:
  - **Hierarchical (Fallback Lookup)**: Priority 1 (Primary ID) $\rightarrow$ Priority 2 (Secondary ID) $\rightarrow$ Priority 3 (Composite Key).
  - **Composite Key Matching**: Matches compound fields (e.g. `txn_date` + `amount`) when sources lack shared global IDs.
  - **Fuzzy Key Matching**: Token-set and Levenshtein similarity key matching for approximate identifiers (e.g., variant email addresses, vendor names).
- **Dynamic Discrepancy Classification**: Identifies and categorizes mismatches dynamically based on configured YAML source names rather than hardcoded schemas.
- **Actionable AI Resolution Guidance**: Suggests practical remediation actions (e.g., tolerance widening, normalization rules, time-window alignments).

---

## 🏗️ Architecture & AI Agent Suite

The platform utilizes a modular, multi-agent architecture orchestrated through [`backend/src/agents/orchestrator_agent.py`](backend/src/agents/orchestrator_agent.py:1):

| Agent | Responsibility | Key File |
|-------|----------------|----------|
| **OrchestratorAgent** | Coordinates workflow execution, data loading, engine dispatch, discrepancy analysis, and reporting. | [`backend/src/agents/orchestrator_agent.py`](backend/src/agents/orchestrator_agent.py:1) |
| **SchemaDiscoveryAgent** | Samples source files, analyzes column overlaps, and uses an LLM (or heuristic fallback) to discover matching keys and comparison fields into `<client>_discovered.yaml`. | [`backend/src/agents/schema_discovery_agent.py`](backend/src/agents/schema_discovery_agent.py:1) |
| **ConfigAgent** | Loads, validates, and parses client YAML configurations into typed Pydantic models. | [`backend/src/agents/config_agent.py`](backend/src/agents/config_agent.py:1) |
| **MatchingAgent / Engine** | Executes deterministic and fuzzy matching algorithms across 2 or 3 sources with confidence scoring. | [`backend/src/core/matching_engine.py`](backend/src/core/matching_engine.py:1) |
| **DiscrepancyAgent** | Classifies discrepancies dynamically based on source names (missing records, single-field, multi-field mismatches). | [`backend/src/agents/discrepancy_agent.py`](backend/src/agents/discrepancy_agent.py:1) |
| **ResolutionAgent** | Evaluates mismatch patterns and produces domain-specific resolution suggestions and automated fix proposals. | [`backend/src/agents/resolution_agent.py`](backend/src/agents/resolution_agent.py:1) |
| **ReportingAgent** | Formats and outputs structured CLI reports and reconciliation summary metrics. | [`backend/src/agents/reporting_agent.py`](backend/src/agents/reporting_agent.py:1) |

---

## 🚀 Quick Start

### 1. Prerequisites

- Python 3.11+
- Node.js 18+ (for Web UI)
- Ollama / LLM endpoint (optional, required for AI Auto-Discovery & Semantic Matching)

### 2. Environment Setup

```powershell
# Clone repository and navigate to backend
cd c:\IBM\ai_project\data-reconciliation-platform\backend

# Install Python dependencies
pip install -r requirements.txt
```

### 3. Running Reconciliation

```powershell
# Run standard deterministic reconciliation (Rule-based, no LLM required)
python backend/scripts/run_reconciliation.py config/my_client.yaml

# Run with LLM enabled (Ollama / Llama 3.2 for AI recommendations and semantic matching)
$env:LLM_PROVIDER = "ollama"
python backend/scripts/run_reconciliation.py config/my_client.yaml
```

### 4. Running AI Auto-Discovery

For unmapped datasets or discovery configs (`auto_discover: true`), use the 2-step workflow:

```powershell
# Step 1: Run discovery to inspect schemas and generate discovered YAML
$env:LLM_PROVIDER = "ollama"
python backend/scripts/run_reconciliation.py config/case_b_date_bucketed.yaml

# Step 2: Review config/case_b_date_bucketed_discovered.yaml and run reconciliation
python backend/scripts/run_reconciliation.py config/case_b_date_bucketed_discovered.yaml
```

---

## 📁 Repository Structure

```
data-reconciliation-platform/
├── backend/
│   ├── scripts/
│   │   └── run_reconciliation.py      # Main CLI reconciliation runner
│   ├── src/
│   │   ├── adapters/                  # Data source connectors (CSV, DB, API)
│   │   ├── agents/                    # Specialized AI & Orchestration Agents
│   │   │   ├── orchestrator_agent.py
│   │   │   ├── schema_discovery_agent.py
│   │   │   ├── config_agent.py
│   │   │   ├── matching_agent.py
│   │   │   ├── discrepancy_agent.py
│   │   │   ├── resolution_agent.py
│   │   │   └── reporting_agent.py
│   │   ├── core/                      # Matching, rules, and config loader
│   │   │   ├── client_config_loader.py
│   │   │   ├── matching_engine.py
│   │   │   ├── reconciliation_engine.py
│   │   │   └── rule_engine.py
│   │   ├── models/                    # Pydantic data models & Enums
│   │   └── utils/                     # LLM clients, logging, helpers
│   └── requirements.txt
├── config/                            # Client reconciliation YAML configs
│   ├── my_client.yaml                 # 3-Way Hierarchical Banking Config
│   ├── composite_client.yaml          # 3-Way Composite Payment Config
│   ├── fuzzy_client.yaml              # 3-Way Fuzzy Email Matching Config
│   ├── case_a_implicit_key.yaml       # 2-Way Implicit Compound Key Config
│   ├── case_b_date_bucketed.yaml      # 2-Way Date-Bucketed Auto-Discovery Config
│   └── case_c_control_totals.yaml     # 2-Way Control Totals Config
├── test_data/                         # Sample test CSV datasets
│   ├── source1.csv, source2.csv, source3.csv
│   ├── case_a_transactions.csv, case_a_payments.csv
│   ├── case_b_transactions.csv, case_b_transactions_summary.csv
│   └── case_c_all_transactions.csv, case_c_control_totals.csv
├── frontend/                          # React Web Dashboard & Configuration UI
└── README.md
```

---

## ⚙️ Configuration Schema

A client configuration file defines data sources, matching strategies, matching keys, and comparison fields:

```yaml
client:
  name: "Case B - Date-Bucketed Summary Client"
  id: "case_b_001"
  description: "Reconcile daily transaction totals against summary reports."
  version: "1.0.0"

data_sources:
  source1:
    name: "Daily Transactions Aggregated Summary"
    type: "csv"
    connection:
      file_path: "test_data/case_b_transactions.csv"
    enabled: true

  source2:
    name: "Daily Summary Report"
    type: "csv"
    connection:
      file_path: "test_data/case_b_transactions_summary.csv"
    enabled: true

matching_strategy:
  auto_discover: false
  strategy_mode: "composite"      # hierarchical | composite | fuzzy
  min_match_confidence: 0.80

matching_keys:
  - field_group: "composite_date_amount"
    match_type: "exact"
    is_primary: true
    composite_key_fields:
      - { source1_field: "txn_date", source2_field: "txn_date", source3_field: null }
      - { source1_field: "amount",   source2_field: "daily_total", source3_field: null }

comparison_fields:
  - field_group: "amount"
    source1_field: "amount"
    source2_field: "daily_total"
    source3_field: null
    match_type: "numeric"
    tolerance: 0.01
    severity: "critical"
    description: "Reconcile daily total sum against ledger summary"
```

---

## 🔍 Field Comparison Types

| Match Type | Description | Configuration Options |
|------------|-------------|-----------------------|
| `exact` | Case-sensitive / exact token matching for IDs, codes, references. | None |
| `fuzzy` | Token-set & Levenshtein similarity for names, descriptions, emails. | `similarity_threshold` (0.0 to 1.0) |
| `numeric` | Absolute numeric comparison for currency, amounts, and counts. | `tolerance` (e.g. `0.01`) |
| `date` | Flexible ISO/standard date parsing with built-in 24-hour window tolerance. | None |
| `categorical` | Case-insensitive and whitespace-normalized status/type matching. | None |
| `semantic` | LLM-based semantic meaning comparison (falls back to fuzzy if LLM is offline). | None |

---

## 📊 Summary of Test Scenarios

| Config File | Sources | Strategy | Purpose |
|-------------|---------|----------|---------|
| [`config/my_client.yaml`](config/my_client.yaml) | 3 | Hierarchical | Standard 3-way banking reconciliation across ledger, processor, and bank statement. |
| [`config/composite_client.yaml`](config/composite_client.yaml) | 3 | Composite | 3-way matching using compound key (`date` + `amount`) when reference IDs differ. |
| [`config/fuzzy_client.yaml`](config/fuzzy_client.yaml) | 3 | Fuzzy | 3-way expense reconciliation with fuzzy email matching (`@company.com` vs `@corp.com`). |
| [`config/case_a_implicit_key.yaml`](config/case_a_implicit_key.yaml) | 2 | Composite | Pairwise reconciliation of transactions and external payment gateway logs. |
| [`config/case_b_date_bucketed.yaml`](config/case_b_date_bucketed.yaml) | 2 | Auto-discover / Composite | Date-bucketed aggregation reconciling raw transactions ($M:1$) against daily summaries. |
| [`config/case_c_control_totals.yaml`](config/case_c_control_totals.yaml) | 2 | Hierarchical | Control total validation between operational logs and financial aggregates. |

---

## 🔒 Security & Compliance

- **Non-Root Execution**: Container setups run unprivileged (`USER 1001`).
- **Secret Protection**: API keys and database credentials load from environment variables / vaults; never stored in code or repository.
- **Local Service Binding**: Services and APIs bind to `127.0.0.1` / localhost.
- **No Sensitive Data Logging**: Personal identifiers and secret tokens are sanitized in logs.
