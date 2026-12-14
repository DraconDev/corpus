# Atlas Architecture and Service Boundaries

**Audience:** Atlas engineering, SRE, support, and security  
**Scope:** Runtime architecture, service ownership, trust boundaries, and regional posture. API details are in `07-api.md`; data handling is in `04-data-model.md`.

Atlas is a multi-tenant event ingestion platform. The production API entry point is `https://api.atlas.example.com`. The architecture is organized around a narrow synchronous admission path and an asynchronous processing path. A client request is acknowledged only after the event has been durably accepted; downstream indexing and delivery do not block that acknowledgement.

## Architectural principles

1. **Tenant identity is established at the edge.** The tenant is derived from validated OIDC claims, never trusted from the event payload. Access tokens last 15 minutes and are issued through OIDC.
2. **Acceptance is durable.** Every accepted event receives an immutable event id and a tenant id before the client receives success.
3. **The synchronous path is bounded.** Authentication, admission, validation, and durable append happen inline. Indexing, querying, and export are asynchronous.
4. **Control plane and data plane are separate.** Tenant configuration and routing do not share a write path with event payload storage.
5. **Regional reads are explicit.** The primary region is `us-east-1`; `eu-west-1` is a read replica, not a write target.

## Runtime request path

A request reaches Atlas Edge at `api.atlas.example.com`. Edge terminates TLS, validates the OIDC access token, resolves the tenant through the Tenant Directory, and applies request-size and batch limits. The Ingest API then coordinates schema validation, tenant policy checks, and assignment of the immutable event id and tenant id. A successful append to the Durable Event Log produces the acknowledgement returned to the client.

Asynchronously, the Durable Event Log feeds the Event Store. The Indexer consumes stored events for Query Service, while Export Service reads stored records for customer-initiated exports. Query and export never participate in ingestion admission.

## Service boundaries

| Service | Owns | Explicitly does not own |
|---|---|---|
| Atlas Edge | TLS termination, OIDC token validation, tenant resolution, rate limiting, request-size and batch enforcement | Event schema validation, event storage |
| Identity Adapter | OIDC claim validation and mapping to an Atlas tenant context | Token issuance, long-lived credentials |
| Tenant Directory | Tenant status, routing metadata, tenant configuration references | Event payloads, query indexes |
| Ingest API | Admission orchestration, request contract, acceptance response | Downstream indexing, customer query authorization |
| Event Validator | Schema, encoding, event-size, batch-count, and tenant-policy validation | Payload enrichment, cross-tenant routing |
| Durable Event Log | Ordered append-only acceptance log, replication, replay | Customer-facing query serving |
| Event Store | Immutable retained events, tenant-scoped records, 30-day standard retention | User authentication, tenant lifecycle |
| Indexer and Query Service | Read models, tenant-scoped search and retrieval | Event ingestion writes |
| Export Service | Asynchronous export jobs and delivery | Extending source retention |
| Control Plane | Tenant lifecycle, configuration, routing changes, release configuration | Event payload processing |
| Observability | Metrics, traces, audit events, service health | Payload logging or cross-tenant data access |

## Tenant and data boundaries

Tenant context flows from the access token into every service call. Event payloads may contain a tenant-like field, but that field is not authoritative. Each accepted event is persisted with the platform-assigned tenant id and an immutable event id; neither is reused or rewritten. Query, export, and support access are constrained to the authenticated tenant. Cross-tenant operational access requires audited authorization and does not use ordinary customer APIs.

## Regional topology and recovery

`us-east-1` is the primary region for ingestion and writes. `eu-west-1` hosts a read replica for read-only query traffic; replica lag means reads there may not immediately reflect newly accepted events. The replica is not a write failover target.

Recovery objectives are **RPO 15 minutes** and **RTO 2 hours**. Standard event retention is **30 days**. Regional failover, restore validation, and degraded-mode procedures are documented in `09-disaster-recovery.md`; retention behavior is detailed in `08-retention.md`.

## Limits and admission boundaries

| Control | Value | Boundary behavior |
|---|---:|---|
| Event size | 256 KB | An event above the limit is not accepted. |
| Events per request | 10,000 | A request above the limit must be split into smaller batches. |
| Access token lifetime | 15 minutes | The client reauthenticates through OIDC. |
| Standard event retention | 30 days | Stored events age out under `08-retention.md`. |
| Recovery point objective | 15 minutes | Maximum targeted data loss. |
| Recovery time objective | 2 hours | Maximum targeted service restoration. |

For example, a 300 KB event is rejected as oversize, while a request containing 10,001 events is rejected at the batch boundary. Neither rejection produces an accepted event id.

## Release and operational boundaries

Production releases follow the Tuesday 14:00 UTC release train. Service owners are responsible for their boundaries, compatibility with adjacent contracts, and rollback plans. Emergency changes are coordinated through `#atlas-oncall`. Operational runbooks, dashboards, and escalation paths are in `06-operations.md` and `10-support.md`; security controls are in `05-security.md`.

## Cross-references

- `01-overview.md` — platform purpose and terminology
- `03-ingestion.md` — ingestion behavior and client workflow
- `04-data-model.md` — event, tenant, and identifier semantics
- `05-security.md` — authentication, authorization, and tenant isolation controls
- `06-operations.md` — deployment, monitoring, and incident procedures
- `07-api.md` — API contracts and error behavior
- `08-retention.md` — retention and deletion rules
- `09-disaster-recovery.md` — regional recovery and restore procedures
- `10-support.md` — support escalation and customer handling
