# Atlas Product Overview

**Audience:** New product, engineering, support, security, and operations stakeholders  
**Purpose:** Establish shared vocabulary and operating facts before deeper Atlas design and runbook documents.

## At a glance

| Attribute | Current description |
|---|---|
| Product | Atlas, a multi-tenant event ingestion platform |
| Production API base URL | https://api.atlas.example.com |
| Primary region | us-east-1 |
| Read replica | eu-west-1 |
| Release train | Tuesday at 14:00 UTC |
| Standard event retention | 30 days |
| Recovery objectives | RPO 15 minutes; RTO 2 hours |
| Access tokens | Issued through OIDC; 15-minute lifetime |
| Normal event limit | 256 KB per event and 10,000 events per request |
| Customer support escalation | #atlas-oncall |

## What Atlas does

Atlas receives events from customers and internal producers through its production API. It is multi-tenant: each accepted event is associated with a tenant, and the platform emits an immutable event id and a tenant id on every accepted event. Those identifiers are the common language for tracing, support, billing analysis, and downstream processing.

An event is the unit of work. A single request may contain one event or many, up to the normal request limit. Atlas is designed around event ingestion rather than interactive query workloads, so stakeholders should think in terms of accepted events, tenant boundaries, retention, and downstream consumers.

## Core concepts

| Concept | Meaning for stakeholders |
|---|---|
| Tenant | The logical customer or organizational boundary. The tenant id appears on accepted events and should be included in support requests. |
| Event | A payload submitted to Atlas. The normal maximum is 256 KB per event. |
| Request or batch | One API call containing events. The normal maximum is 10,000 events per request. |
| Event id | An immutable identifier emitted by Atlas for each accepted event. Use it for tracing and support. |
| Tenant id | An identifier emitted by Atlas for each accepted event. Use it to preserve tenant context downstream. |
| Access token | An OIDC-issued credential valid for 15 minutes. |
| Region | us-east-1 is the primary region; eu-west-1 is a read replica. |
| Retention | Standard event retention is 30 days. |

## Ingestion lifecycle

1. Obtain an access token through OIDC. Treat it as short-lived
