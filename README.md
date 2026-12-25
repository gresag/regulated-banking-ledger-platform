# Regulated Banking Ledger Platform

A banking ledger and data platform built for European financial compliance (**DSGVO/GDPR, DORA, BaFin MaRisk, and BSI C5**). Engineered with **Terraform, Kubernetes (CNCF), MinIO, PySpark, and dbt-duckdb**.

---

## Regulatory Context & Compliance

Financial institutions operating in Germany and the EU must enforce strict technical controls across data sovereignty, customer privacy, operational resilience, and financial auditability.

| Regulation | Scope & Authority | Core Requirement | Platform Enforcement |
| :--- | :--- | :--- | :--- |
| **DSGVO / GDPR** | EU Data Protection (Art. 5, 25, 44) | Strict EU data residency and privacy-by-design minimization of customer PII. | Region locked to `eu-central-1` (Frankfurt) via Terraform validation; salted SHA-256 hashing of German IBANs (`DE89...`) and account holders before Silver. |
| **DORA** | EU Digital Operational Resilience Act | ICT operational resilience, continuous telemetry, and tamper-evident incident/run logging. | OpenTelemetry Collector captures pipeline metrics; S3 Object Lock (WORM) prevents deletion or alteration of audit logs. |
| **BaFin MaRisk** | German Federal Financial Supervisory Authority | Double-entry accounting integrity, data lineage, and segregation of duties. | dbt reconciliation tests enforce `total_debits == total_credits`; malformed transactions are isolated in `quarantine/`. |
| **BSI C5** | German Federal Office for Information Security | Zero-trust network segmentation and strict least-privilege identity governance. | Kubernetes `NetworkPolicies` isolate storage from compute; MinIO IAM policies restrict access to explicitly named buckets and prefixes (deny by default). |

---

## Data Flow & System Architecture

```mermaid
flowchart TD
    GEN["banking_faker_producer.py<br/>Faker de_DE SEPA Double-Entry Ledger"] -->|"Write-Only IAM: svc-ingest"| BRZ[("MinIO: bronze/<br/>Raw Landing Zone eu-central-1")]

    BRZ -->|"Read-Only IAM: svc-spark-etl"| SPK["silver_pii_masking.py<br/>PySpark Job on Kubernetes"]
    SPK -->|"German IBAN and Amount Validation"| VAL{"Valid Record?"}

    VAL -->|"No - 2% Malformed"| QRT[("MinIO: quarantine/<br/>Rejected Records + Reason")]
    VAL -->|"Yes - Salted SHA-256 PII"| SLV[("MinIO: silver/<br/>DSGVO Masked Parquet")]

    SPK -->|"Immutable Run Metrics"| AUD[("MinIO: audit-logs/<br/>S3 Object Lock WORM")]
    SPK --> OTEL["OpenTelemetry Collector<br/>CNCF Observability"]

    SLV -->|"Read-Only IAM: svc-dbt-read"| DBT["dbt-duckdb<br/>Staging to Intermediate to Marts"]
    DBT -->|"assert_ledger_balanced.sql"| GLD[("MinIO: gold/<br/>Reconciled Ledger Marts")]
    DBT --> AUD
    DBT --> OTEL
```

## MinIO Storage Layout & IAM Scoping

```mermaid
flowchart LR
    subgraph Accounts ["Scoped IAM Service Accounts"]
        ING["svc-ingest"]
        ETL["svc-spark-etl"]
        DBT["svc-dbt-read"]
    end

    subgraph Buckets ["MinIO Lakehouse eu-central-1"]
        B1[("bronze/<br/>transactions/YYYY/MM/DD/batch.jsonl")]
        B2[("quarantine/<br/>transactions/rejected.parquet")]
        B3[("silver/<br/>transactions/masked.parquet")]
        B4[("gold/<br/>marts/ledger.parquet")]
        B5[("audit-logs/ WORM<br/>etl/silver_masking_run.json")]
    end

    ING -->|"s3:PutObject"| B1
    ETL -->|"s3:GetObject, ListBucket"| B1
    ETL -->|"s3:PutObject"| B2
    ETL -->|"s3:PutObject"| B3
    ETL -->|"s3:PutObject"| B5
    DBT -->|"s3:GetObject, ListBucket"| B3
    DBT -->|"s3:PutObject"| B4
    DBT -->|"s3:PutObject"| B5
```

| Service Account | Allowed Actions | Scoped Resource | Denied |
| :--- | :--- | :--- | :--- |
| **`svc-ingest`** | `s3:PutObject` | `bronze/*` | Cannot read `bronze/`, `silver/`, `gold/`, or `audit-logs/` |
| **`svc-spark-etl`** | `s3:GetObject`, `s3:ListBucket`, `s3:PutObject` | Read `bronze/*`; Write `silver/*`, `quarantine/*`, `audit-logs/*` | Cannot delete objects or modify `gold/` |
| **`svc-dbt-read`** | `s3:GetObject`, `s3:ListBucket`, `s3:PutObject` | Read `silver/*`; Write `gold/*`, `audit-logs/*` | Cannot access raw PII in `bronze/` |

---

## Project Structure

```text
regulated-banking-ledger-platform/
├── .github/
│   └── workflows/
│       ├── ci-security-compliance.yml      # Checkov IaC scan (eu-central-1 gate), ruff & sqlfluff
│       └── ci-data-tests.yml               # Pytest (Faker & PySpark masking) + dbt reconciliation tests
│
├── infra/
│   ├── k8s/
│   │   ├── base/
│   │   │   ├── namespaces.yaml             # Isolates storage and data-pipelines namespaces
│   │   │   ├── minio.yaml                  # MinIO deployment locked to MINIO_SITE_REGION=eu-central-1
│   │   │   ├── network-policies.yaml       # Zero-Trust ingress restriction on port 9000
│   │   │   └── otel-collector.yaml         # CNCF OpenTelemetry metrics & trace collector
│   │   └── overlays/local/
│   │       └── kustomization.yaml          # Local Kind cluster overlay
│   │
│   └── terraform/
│       ├── environments/local/
│       │   ├── main.tf                     # Local MinIO provider configuration
│       │   ├── variables.tf                # Hardcoded eu-central-1 validation rule
│       │   └── outputs.tf
│       └── modules/minio_lakehouse/
│           ├── buckets.tf                  # bronze, silver, gold, quarantine + WORM audit-logs
│           └── iam.tf                      # Least-privilege svc-ingest, svc-spark-etl & svc-dbt-read
│
├── src/
│   ├── ingestion/
│   │   └── banking_faker_producer.py       # Faker (de_DE) paired DEBIT/CREDIT SEPA generator
│   └── spark_jobs/
│       └── silver_pii_masking.py           # DE IBAN regex check, quarantine routing & SHA-256 hashing
│
├── dbt_warehouse/
│   ├── models/
│   │   ├── staging/                        # stg_transactions — typed Silver Parquet views
│   │   ├── intermediate/                   # int_ledger_entries — paired debit/credit checks
│   │   └── marts/                          # mart_daily_ledger · mart_quarantine_summary
│   ├── tests/
│   │   └── assert_ledger_balanced.sql      # Fails build if total_debits != total_credits
│   └── dbt_project.yml
│
├── tests/
│   ├── test_faker_generator.py             # Validates DE IBAN format & double-entry balance
│   └── test_silver_masking.py              # Proves zero raw IBANs or names leak into Silver
│
├── Makefile                                # Single-command cluster, Terraform, pipeline & test execution
└── requirements.txt
```

---

## Tech Stack

| Layer | Technology | Why This Choice |
| :--- | :--- | :--- |
| **Infrastructure as Code** | Terraform (`aminueza/minio`) | Declaratively provisions Medallion buckets, Object Lock retention, and least-privilege IAM policies. |
| **Container Orchestration** | Kubernetes (`kind`) + Kustomize | Mirrors production cloud clusters locally; separates `storage` and `data-pipelines` namespaces. |
| **Zero-Trust Security** | CNCF Kubernetes `NetworkPolicies` | Enforces default-deny ingress on MinIO, allowing traffic solely from authorized pipeline pods on port `9000`. |
| **Observability** | CNCF OpenTelemetry Collector | Standardizes pipeline execution metrics, quarantine counts, and latency traces for DORA compliance. |
| **Object Storage** | MinIO (`eu-central-1`) | S3-compatible object store supporting native S3 Object Lock (`WORM`) and AWS-style IAM policy evaluation. |
| **Data Simulation** | Python (`Faker de_DE` + `boto3`) | Generates realistic German IBANs (`DE89...`), BICs, and balanced double-entry accounting pairs. |
| **Distributed Processing** | PySpark | Validates IBAN formats at scale, isolates corrupt rows into quarantine, and hashes PII before disk persistence. |
| **Transformation & Quality** | `dbt-duckdb` | Queries Parquet directly from MinIO over S3 without heavy database overhead; enforces double-entry invariants. |
| **CI/CD & Policy-as-Code** | GitHub Actions, `checkov`, `ruff` | Automated static security scanning blocks non-EU regions (`eu-central-1` gate) and unrestricted IAM access. |

---

## Prerequisites & Quick Start

* **Tools:** Docker Desktop, `kubectl`, `kind`, Terraform (`v1.6+`), and Python `3.11+`.

### 1 — Clone & set up Python environment
```bash
git clone https://github.com/gresag/regulated-banking-ledger-platform.git
cd regulated-banking-ledger-platform
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 2 — Start Kubernetes & deploy MinIO + Zero-Trust NetworkPolicies
```bash
make cluster-up
kubectl get pods -A
```

### 3 — Provision buckets, IAM accounts & WORM Object Lock
```bash
make tf-apply
```

### 4 — Run the end-to-end banking pipeline & test suites
```bash
make run-pipeline
make test-all
```

### 5 — Verify services & endpoints

| Service | Endpoint / Namespace | Credentials / Purpose |
| :--- | :--- | :--- |
| **MinIO S3 API** | `http://localhost:9000` (`storage`) | S3 lakehouse endpoint (`eu-central-1`) |
| **MinIO Console** | `http://localhost:9001` (`storage`) | `minioadmin` / `minioadmin123` (inspect buckets, IAM & WORM locks) |
| **OpenTelemetry** | `otel-collector.data-pipelines:4317` | OTLP gRPC receiver for pipeline telemetry |

---

## Banking & Compliance Rules

### 1. Double-Entry Ledger Invariant (`BaFin MaRisk`)
* **DEBIT leg:** Sender account (`DE` IBAN, `amount > 0`, `EUR`) paired by `tx_id`.
* **CREDIT leg:** Receiver account (`DE` IBAN, identical `amount`, `EUR`).
* **Reconciliation Gate:** `dbt_warehouse/tests/assert_ledger_balanced.sql` fails the build if `SUM(debit_amount) != SUM(credit_amount)`.

### 2. DSGVO Privacy & Quarantine Rules (`DSGVO Art. 5 & 25`)
* **IBAN Validation:** Records failing `^DE[0-9]{20}$` or `amount <= 0` route to `quarantine/` with an explicit `quarantine_reason`.
* **Salted Pseudonymization:** Valid `iban` and `holder_name` fields are hashed via `SHA-256(salt + value)` and dropped before writing to `silver/`.

---

## Key Design Decisions

* **MinIO with S3 Object Lock:** Mirrors AWS S3 APIs (`boto3` / `s3a://`) and enforces true WORM immutability on `audit-logs/`.
* **`dbt-duckdb` over a separate database server:** Queries Parquet directly from MinIO via S3 HTTPFS, keeping resource usage low while preserving SQL lineage and automated testing.
* **Kubernetes `NetworkPolicies`:** Demonstrates CNCF zero-trust segmentation by isolating `storage` and `data-pipelines` namespaces.
* **Terraform validation blocks + `checkov` CI:** Treats EU data residency (`eu-central-1`) as testable code.

---

## Testing & Quality Gates

```bash
pytest tests/ -v
checkov -d infra/terraform/
cd dbt_warehouse && dbt build
```

## License

MIT
