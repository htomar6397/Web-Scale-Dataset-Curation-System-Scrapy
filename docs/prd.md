# Web-Scale Dataset Curation System
## Product Requirements Document

| | |
|---|---|
| **Document Version** | v1.0 |
| **Status** | Draft — For Review |
| **Priority** | P0 — Critical |
| **Domain** | MLOps / Data Engineering |
| **Horizon** | 12 Months |
| **Date** | June 2026 |
| **Classification** | Internal / Confidential |

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem Statement](#2-problem-statement)
3. [Goals & Success Metrics](#3-goals--success-metrics)
4. [System Architecture Overview](#4-system-architecture-overview)
5. [Detailed Feature Requirements](#5-detailed-feature-requirements)
6. [User Stories & Use Cases](#6-user-stories--use-cases)
7. [Technical Requirements](#7-technical-requirements)
8. [Data Pipeline Specifications](#8-data-pipeline-specifications)
9. [Risks & Mitigations](#9-risks--mitigations)
10. [Milestones & Timeline](#10-milestones--timeline)
11. [Dependencies & Assumptions](#11-dependencies--assumptions)
12. [Appendices](#12-appendices)

---

## 1. Executive Summary

The Web-Scale Dataset Curation System (WSDCS) is a purpose-built, end-to-end AI/ML data infrastructure platform designed to acquire, process, deduplicate, quality-filter, and publish training-ready datasets at internet scale. The system addresses the critical bottleneck in large model training pipelines: the absence of a reliable, reproducible, and auditable path from raw web content to high-quality curated datasets compatible with the Hugging Face Datasets ecosystem.

Modern AI model performance is tightly coupled to data quality and scale. Organizations investing in foundation model development or fine-tuning workflows require petabyte-scale curated corpora with provenance tracking, quality guarantees, and governance-ready metadata. WSDCS closes this gap by integrating best-in-class open-source tooling (Scrapy, BeautifulSoup, Apache Spark, MongoDB) under a unified orchestration layer.

| Metric | Target |
|---|---|
| **10B+** | Documents Targeted |
| **99.5%** | Dedup Accuracy |
| **< 48h** | Full Pipeline SLA |
| **PB-Scale** | Storage Support |

---

## 2. Problem Statement

### 2.1 Current State Challenges

AI/ML practitioners building large-scale language, vision, or multimodal models face compounding data challenges that are inadequately addressed by existing tooling:

- **Fragmented Acquisition:** Web crawling, API polling, and document ingestion are handled by disconnected scripts with no unified retry, politeness, or deduplication logic.
- **Scale-Induced Quality Degradation:** At billions of documents, manual quality review is infeasible. Automated filtering heuristics exist but are not standardized or reproducible across teams.
- **Near-Duplicate Contamination:** Boilerplate content, mirror sites, and paraphrased documents inflate apparent corpus size while introducing training bias and benchmark leakage.
- **Reproducibility Gaps:** Dataset provenance — including source URLs, crawl timestamps, filtering parameters, and version lineage — is rarely captured in a query-able form.
- **Ecosystem Incompatibility:** Raw crawl outputs require significant manual transformation before they can be consumed by Hugging Face Datasets or Apache Spark ML pipelines.

### 2.2 Business Impact

| Pain Point | Business Consequence |
|---|---|
| No deduplication at scale | Model overfitting, memorization, privacy risks |
| Ad-hoc quality filtering | Degraded model benchmarks, wasted compute |
| Lack of provenance tracking | Compliance failures, inability to honor data removal requests |
| Manual pipeline orchestration | Multi-week iteration cycles, high engineering overhead |
| No HF Datasets integration | Forced re-engineering for each downstream training job |

---

## 3. Goals & Success Metrics

### 3.1 Primary Goals

1. Deliver a production-grade web-scale crawling layer using Scrapy capable of sustained acquisition of 50M+ documents per day with configurable politeness and scope controls.
2. Integrate BeautifulSoup-powered content extraction pipelines that normalize HTML into structured text, metadata, and media references with >98% parse success rates.
3. Build an Apache Spark-based distributed processing engine for deduplication, quality scoring, and filtering that scales linearly to terabytes of daily ingestion.
4. Establish a MongoDB-backed provenance and metadata store with sub-100ms query latency for document-level lineage, filtering history, and compliance audit trails.
5. Publish curated datasets as Hugging Face Datasets-compatible artifacts with versioned splits, data cards, and streaming support.

### 3.2 Non-Goals

- Real-time or streaming ML inference capabilities (out of scope for v1.0).
- First-party content creation or annotation tooling.
- Model training, fine-tuning, or evaluation infrastructure.
- Support for proprietary crawl targets requiring authenticated access (deferred to v1.2).

### 3.3 Key Performance Indicators

| KPI | Baseline | Target v1.0 | Target v1.2 |
|---|---|---|---|
| Daily crawl throughput | ~5M docs | 50M docs | 200M docs |
| Near-duplicate removal rate | ~70% | >99.5% | >99.8% |
| Pipeline end-to-end latency | ~7 days | <48 hours | <12 hours |
| Quality filter precision | Unmeasured | >92% | >96% |
| Provenance query latency | >5s | <100ms | <50ms |
| HF Datasets publish time | Manual (days) | <2 hours | <30 min |

---

## 4. System Architecture Overview

WSDCS is structured as a five-stage pipeline with distinct compute, storage, and orchestration concerns at each stage. The architecture prioritizes horizontal scalability, fault tolerance, and full data lineage capture.

| Stage | Layer | Primary Tools | Output | SLA |
|---|---|---|---|---|
| 1 | Acquisition | Scrapy, rotating proxies, Bloom filter | Raw HTML + metadata | 50M docs/day |
| 2 | Extraction | BeautifulSoup4, lxml, charset-normalizer | Structured text + schema.org metadata | <2s per doc |
| 3 | Processing | Apache Spark 3.x, Delta Lake | Deduplicated, scored corpus | <24h for 1B docs |
| 4 | Storage & Index | MongoDB Atlas, S3-compatible object store | Queryable provenance graph | <100ms p99 query |
| 5 | Publication | Hugging Face Datasets, Arrow/Parquet | Versioned dataset artifacts | <2h publish cycle |

### 4.1 Architecture Principles

- **Immutable Raw Storage:** Raw crawl artifacts are never modified post-ingestion; all transformations produce new versioned outputs.
- **Schema-on-Read Extraction:** MongoDB stores flexible document schemas allowing retroactive re-processing without re-crawling.
- **Idempotent Processing:** All Spark jobs are designed to be safely re-run on failure without producing duplicate outputs.
- **Separation of Concerns:** Acquisition, transformation, and publication layers are independently deployable and scalable.

---

## 5. Detailed Feature Requirements

### 5.1 Web Acquisition Layer — Scrapy

The acquisition layer is responsible for discovering, scheduling, fetching, and persisting raw web documents at scale. It must operate within the ethical and legal constraints of robots.txt compliance, rate limiting, and scope configuration.

#### 5.1.1 Core Crawler Requirements

- Distributed spider execution supporting >1,000 concurrent domains per node.
- Configurable politeness policies: per-domain crawl delay (default 1s), concurrent request caps, and backoff on HTTP 429/503 responses.
- robots.txt parsing and enforcement with override capability for allowlisted domains.
- Automatic URL deduplication using a distributed Bloom filter (false positive rate < 0.1%).
- Support for crawl boundary enforcement by domain, URL pattern, depth, and content type.
- Incremental re-crawl scheduling based on last-modified headers and configurable refresh intervals.

#### 5.1.2 Resilience & Observability

- Per-spider retry queues with exponential backoff (max 5 retries, base interval 30s).
- Dead-letter queue for persistently failing URLs with alerting to on-call channel.
- Real-time Prometheus metrics: crawl rate, error rate, DNS failures, byte throughput.
- Crawl state persistence — spider jobs must survive node restarts without re-crawling completed URLs.

---

### 5.2 Content Extraction Layer — BeautifulSoup

Raw HTML fetched by Scrapy must be transformed into clean, structured text suitable for downstream NLP processing. The extraction layer handles DOM parsing, main-content identification, metadata extraction, and encoding normalization.

#### 5.2.1 Extraction Requirements

- Primary parser: lxml backend for BeautifulSoup4 (fallback: html.parser for malformed HTML).
- Main content extraction using a custom readability algorithm; discard navigation, ads, and boilerplate.
- Structured metadata extraction: title, author, publication date, language, canonical URL, Open Graph tags, schema.org microdata.
- Encoding detection and normalization via charset-normalizer; output UTF-8 for all documents.
- Language identification using fastText compact model (langdetect as fallback); store ISO 639-1 code.
- Table extraction to JSON; preserve semantic structure for scientific and financial documents.

#### 5.2.2 Quality Gates at Extraction

- Minimum token count: 100 tokens (configurable per corpus target).
- Maximum boilerplate ratio: extracted text / raw HTML > 15% required to proceed.
- Reject documents where language detection confidence < 0.85.

---

### 5.3 Distributed Processing Engine — Apache Spark

The Spark layer handles the compute-intensive operations that cannot scale on single-node infrastructure: exact and near-duplicate detection, quality scoring, and corpus-level analytics.

#### 5.3.1 Deduplication Pipeline

- **Exact deduplication:** MD5 content hash computed at extraction time; Spark join on `content_hash` with drop-duplicate semantics.
- **Near-duplicate detection** using MinHash LSH (Jaccard similarity threshold = 0.80, configurable). Each document represented as a set of 5-gram shingles.
- **URL normalization deduplication:** canonical URL resolves www, trailing slashes, and UTM parameters before hash comparison.
- **Cross-domain duplicate detection:** content originating from syndicated feeds or mirror sites is identified and a canonical source elected based on domain trust score.
- **Deduplication audit log:** every dropped document records reason (`exact_match` / `near_duplicate`), primary document ID, and similarity score.

#### 5.3.2 Quality Scoring Framework

Each document receives a composite quality score Q ∈ [0, 1] derived from the following signals:

| Signal | Weight | Description |
|---|---|---|
| Perplexity Score | 25% | KenLM 5-gram model; high perplexity flags incoherent or spam text |
| Lexical Diversity | 20% | Type-token ratio over sliding 500-token window |
| Structural Integrity | 20% | Sentence boundary detection; penalizes lists masquerading as prose |
| Domain Trust Score | 15% | Precomputed domain reputation index from Common Crawl metadata |
| Harmful Content Score | 10% | Classifier confidence for NSFW, PII density, and hate speech |
| Freshness Bonus | 10% | Recency signal from crawl timestamp vs. document modification date |

#### 5.3.3 Spark Infrastructure Requirements

- Apache Spark 3.5.x on Kubernetes (Spark Operator) or EMR-compatible managed cluster.
- Delta Lake for ACID-compliant storage with time-travel for dataset versioning.
- Spark jobs parameterized via Hydra config; all tunable thresholds externalized.
- Estimated cluster sizing for 1B document corpus: 20 worker nodes, 32 vCPU / 128 GB RAM each.

---

### 5.4 Provenance & Metadata Store — MongoDB

MongoDB serves as the operational data store for document-level metadata, provenance graphs, and pipeline audit logs. Its flexible document model accommodates the variable schema of web documents while supporting rich query patterns required for compliance and data governance.

#### 5.4.1 Data Model

| Collection | Key Fields |
|---|---|
| `documents` | `content_hash`, `url`, `crawl_ts`, `lang`, `quality_score`, `dedupe_status`, `dataset_version` |
| `domain_registry` | `domain`, `trust_score`, `crawl_policy`, `last_crawled`, `robots_txt_hash` |
| `pipeline_runs` | `run_id`, `stage`, `start_ts`, `end_ts`, `input_count`, `output_count`, `parameters` |
| `filter_audit` | `doc_id`, `filter_name`, `filter_version`, `decision`, `score`, `ts` |
| `dataset_versions` | `version`, `hf_repo_id`, `split_config`, `doc_count`, `publish_ts`, `lineage_run_ids` |

#### 5.4.2 Query & Performance Requirements

- Compound index on `(url_hash, crawl_ts)` for O(1) deduplication lookups during acquisition.
- Atlas Search index on content metadata fields for full-text compliance queries.
- Change Streams on `documents` collection to trigger downstream Spark processing.
- p99 query latency < 100ms for single-document lookups; < 2s for aggregation pipelines over 100M documents.
- Data retention policy: raw document metadata retained for 24 months; content hashes retained indefinitely.

---

### 5.5 Dataset Publication — Hugging Face Datasets

The publication layer transforms curated, quality-filtered Spark outputs into production-grade Hugging Face Datasets artifacts, including dataset cards, versioned repository pushes, and streaming-compatible Parquet shards.

#### 5.5.1 Publication Requirements

- Output format: Apache Arrow / Parquet shards with configurable shard size (default: 1 GB compressed).
- Automatic dataset card (`README.md`) generation: corpus statistics, quality thresholds used, language distribution, crawl date range, and filtering methodology.
- Versioned Hub pushes using `datasets.push_to_hub` with tag corresponding to pipeline run ID.
- Split configuration: train/validation/test splits with configurable ratios and stratification by language and domain.
- Streaming compatibility: dataset shards published to enable `datasets.load_dataset(..., streaming=True)` without full download.
- Private repository support with organization-scoped access tokens stored in Vault.

#### 5.5.2 Dataset Schema (Standard Fields)

| Field | Type | Description |
|---|---|---|
| `text` | `string` | Cleaned, extracted document text (UTF-8) |
| `url` | `string` | Canonical source URL |
| `language` | `string` | ISO 639-1 language code |
| `quality_score` | `float32` | Composite quality score Q ∈ [0, 1] |
| `domain` | `string` | Registered domain (eTLD+1) |
| `crawl_timestamp` | `int64` | Unix epoch of crawl, UTC |
| `content_hash` | `string` | SHA-256 of raw extracted text |
| `dataset_version` | `string` | Semantic version of parent dataset release |

---

## 6. User Stories & Use Cases

### 6.1 Personas

| Persona | Description |
|---|---|
| **ML Engineer** | Builds and fine-tunes language models; needs reproducible, high-quality training corpora with minimal manual preprocessing. |
| **Data Engineer** | Owns pipeline reliability and scalability; needs observable, fault-tolerant, and parameterizable Spark jobs. |
| **Research Scientist** | Designs filtering criteria and quality metrics; needs rapid iteration on thresholds with before/after corpus analytics. |
| **MLOps / Infra Lead** | Manages cluster resources and cost; needs autoscaling policies and cost-per-document telemetry. |
| **Legal / Compliance** | Audits data sourcing and removal; needs queryable provenance with URL-to-document traceability and audit logs. |

### 6.2 Key User Stories

#### ML Engineer

- As an ML Engineer, I want to download a versioned, deduplicated English web corpus in Hugging Face Datasets format in under 10 minutes, so that I can start a training run without custom preprocessing.
- As an ML Engineer, I want to filter corpus subsets by quality score threshold via a single configuration parameter, so that I can experiment with data quality vs. quantity tradeoffs.

#### Data Engineer

- As a Data Engineer, I want Spark pipeline failures to be automatically retried with the last successful checkpoint, so that I do not need to reprocess already-completed shards.
- As a Data Engineer, I want per-stage Prometheus metrics exported to Grafana dashboards, so that I can diagnose performance regressions within minutes of deployment.

#### Research Scientist

- As a Research Scientist, I want to define a custom quality filter in Python and inject it into the pipeline via a plugin interface, so that I can test new heuristics without modifying core pipeline code.

#### Legal / Compliance

- As a Compliance Officer, I want to query MongoDB for all dataset versions containing documents from a specific domain, so that I can process data removal requests within the legally required 30-day window.

---

## 7. Technical Requirements

### 7.1 Technology Stack

| Layer | Technology | Version / Config | Rationale |
|---|---|---|---|
| Crawling | Scrapy | 2.11+, Twisted async | Battle-tested at 100M+ URL scale |
| HTML Parsing | BeautifulSoup4 + lxml | 4.12+ / 5.1+ | Handles malformed HTML, fastest parser |
| Distributed Compute | Apache Spark | 3.5.x, PySpark | Industry standard for petabyte ETL |
| Metadata Store | MongoDB Atlas | 7.0+, WiredTiger | Flexible schema, Atlas Search built-in |
| Dataset Publishing | HF Datasets | 2.x, Arrow backend | Ecosystem standard for ML datasets |
| Deduplication | DataSketch MinHash LSH | 1.x | Probabilistic, memory-efficient at scale |
| Storage Layer | Delta Lake + S3/GCS | 3.x | ACID, time-travel, schema evolution |
| Orchestration | Apache Airflow | 2.8+ | DAG-based pipeline scheduling |
| Observability | Prometheus + Grafana | Latest stable | Standard OSS monitoring stack |
| Secrets Management | HashiCorp Vault | 1.15+ | Centralized credential management |

### 7.2 Infrastructure Requirements

- Deployment target: Kubernetes 1.28+ (EKS, GKE, or on-premise). All components containerized with Helm charts.
- Minimum crawl tier: 10 Scrapy worker nodes, 8 vCPU / 32 GB RAM each, with auto-scaling up to 50 nodes.
- Spark cluster: minimum 5 driver/master nodes; worker auto-scaling from 10 to 100 nodes based on queue depth.
- Object storage: S3-compatible endpoint with versioning enabled; raw crawl data in Standard tier, processed data in Intelligent-Tiering.
- MongoDB: 3-node replica set minimum; Atlas M30 instance or equivalent for production.

### 7.3 Security Requirements

- All inter-service communication encrypted via mTLS; TLS 1.3 minimum for external connections.
- MongoDB access via x.509 certificate authentication; no username/password credentials in deployment manifests.
- Crawler outbound traffic proxied through rotating residential proxies with IP allowlisting for target domains.
- PII detection Spark stage: documents containing high-confidence PII (emails, SSNs, phone numbers) flagged for review before publication.
- GDPR/CCPA compliance: Right-to-Erasure implemented via `content_hash` blacklist propagated to all dataset versions within 72 hours of request.

---

## 8. Data Pipeline Specifications

### 8.1 Pipeline DAG Overview

The end-to-end pipeline is orchestrated as an Airflow DAG with the following stage dependencies:

> **Stage 1:** `crawl_scheduler` → `scrapy_workers` → `raw_storage (S3/GCS)` — Daily batch, parallelized by domain shard

> **Stage 2:** `extraction_workers (BeautifulSoup)` → `mongo_ingest` — Triggered by S3 event notification on raw shard completion

> **Stage 3:** `spark_dedup` → `spark_quality_score` → `spark_filter` → `delta_lake_write` — Runs after extraction reaches 80% completion

> **Stage 4:** `hf_publish_job` → `dataset_card_gen` → `hub_push` → `version_tag` — Triggered on successful Spark filter stage

### 8.2 Quality Filter Thresholds (Default v1.0)

| Parameter | Default Value |
|---|---|
| Minimum quality score (Q) | 0.45 |
| Minimum document length (tokens) | 100 |
| Maximum document length (tokens) | 100,000 |
| MinHash Jaccard threshold (near-dup) | 0.80 |
| PII density threshold (flag) | >0.02 (2% of tokens) |
| Language detection confidence | >0.85 |
| Perplexity upper bound (KenLM) | P95 of language-specific distribution |

---

## 9. Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|
| Target sites implement aggressive bot detection | High | High | Rotating proxy pool, user-agent randomization, crawl rate throttling | Infra Lead |
| Spark cluster cost overrun at full scale | Medium | High | Spot/preemptible instance policy, autoscaling caps, cost-per-TB alerting | MLOps Lead |
| Quality model underperforms on non-English corpora | Medium | Medium | Per-language KenLM models, language-stratified evaluation sets before v1.0 GA | Research Scientist |
| GDPR erasure request at scale (>10K/month) | Low | High | Pre-built erasure pipeline with SLA monitoring; hash-based propagation takes <1h | Legal / Compliance |
| MongoDB Atlas outage impacting provenance queries | Low | Medium | Active-active replica across 2 regions; Spark jobs tolerate metadata lag with eventual consistency | Data Engineer |
| HF Datasets API breaking changes | Low | Low | Pin datasets library version in CI; automated compatibility tests on library updates | ML Engineer |

---

## 10. Milestones & Timeline

| Phase | Milestone | Deliverables | Target Date |
|---|---|---|---|
| M0 | Project Kickoff | Team assembly, environment setup, initial architecture review | Week 1 |
| M1 | Crawl Infrastructure | Scrapy cluster on K8s, Bloom filter dedup, politeness controls, Prometheus metrics | Week 6 |
| M2 | Extraction Pipeline | BeautifulSoup worker fleet, language detection, quality gates, MongoDB ingestion | Week 10 |
| M3 | Spark Processing v1 | Exact dedup, MinHash LSH near-dedup, quality scoring framework, Delta Lake output | Week 16 |
| M4 | Publication & Governance | HF Datasets publish pipeline, dataset cards, versioning, GDPR erasure workflow | Week 20 |
| M5 | Scale Validation | 10B document load test, cost baseline, performance tuning, runbooks | Week 24 |
| M6 | v1.0 GA | Security audit passed, SLA targets met, documentation complete, stakeholder sign-off | Week 28 |

---

## 11. Dependencies & Assumptions

### 11.1 External Dependencies

- Cloud provider agreement in place (AWS, GCP, or Azure) with committed compute quota for Spark autoscaling.
- Hugging Face organization account with write access to dataset repositories; API token managed in Vault.
- MongoDB Atlas organization with M30+ tier provisioned; Atlas Search enabled.
- Rotating proxy pool vendor contract established with minimum 10M residential IPs.

### 11.2 Internal Dependencies

- **Platform / Infra team:** Kubernetes cluster provisioning and Helm chart deployment pipeline.
- **Security team:** mTLS certificate issuance, Vault namespace allocation, penetration testing schedule.
- **Legal team:** Data sourcing policy sign-off; robots.txt compliance framework review.

### 11.3 Assumptions

- The primary corpus language targets are English, Spanish, French, German, Chinese, and Japanese for v1.0.
- Average compressed document size is approximately 5 KB; 50M documents/day ~ 250 GB/day raw storage.
- Downstream model training pipelines will consume datasets via Hugging Face Datasets streaming API, not raw object storage.
- Compliance requests (erasure, access) will not exceed 1,000 per month in v1.0 operational period.

---

## 12. Appendices

### 12.1 Glossary

| Term | Definition |
|---|---|
| **MinHash LSH** | Locality-Sensitive Hashing with MinHash signatures for approximate set similarity estimation at scale. |
| **Delta Lake** | An open-source storage layer providing ACID transactions and scalable metadata handling on top of object storage. |
| **KenLM** | An n-gram language model library used here for perplexity-based quality scoring of text documents. |
| **Bloom Filter** | A space-efficient probabilistic data structure used to test whether an element is a member of a set. |
| **HF Datasets** | Hugging Face's open-source library for accessing and sharing datasets; built on Apache Arrow. |
| **eTLD+1** | Effective Top-Level Domain plus one label; e.g., `example.co.uk`. Used for domain-level attribution. |
| **PII** | Personally Identifiable Information; includes names, emails, phone numbers, government IDs, etc. |
| **GDPR** | General Data Protection Regulation — EU regulation governing personal data processing and individual rights. |

### 12.2 Related Documents

- System Design Document — `WSDCS-SDD-v1.0`
- Security & Compliance Review — `WSDCS-SCR-v1.0`
- Data Governance Policy — `DGP-2026-Q2`
- Runbook: Spark Cluster Operations — `OPS-SPARK-001`
- Runbook: GDPR Erasure Workflow — `OPS-GDPR-001`

### 12.3 Revision History

| Version | Date | Author | Summary of Changes |
|---|---|---|---|
| v1.0 | June 2026 | Product Team | Initial release — complete first draft for stakeholder review |

---

*Proprietary & Confidential — Web-Scale Dataset Curation System PRD v1.0*