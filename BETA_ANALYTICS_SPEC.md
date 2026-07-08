# Beta Analytics Specification

## Overview
This document defines the analytics framework for monitoring the CampusAtlas V1 beta program. It specifies the metrics to be tracked, their definitions, calculation methods, collection frequency, and visualization approach to evaluate system health, user engagement, and performance during the beta period.

## Analytics Goals
1. Quantify user engagement and adoption patterns
2. Monitor system performance and reliability
3. Measure effectiveness of core features (search, grounding, citations)
4. Identify usability issues and friction points
5. Provide data-driven insights for release decision

## Data Collection Infrastructure
- **Primary Source:** Application logs and instrumented events
- **Secondary Source:** Prometheus metrics (system-level)
- **Storage:** Time-series database (Prometheus) with Grafana for visualization
- **Privacy:** All user-level data is pseudonymized; IP addresses masked after 24 hours
- **Retention:** Beta analytics data retained for 90 days post-beta

## Key Metrics to Track

### Engagement Metrics
| Metric | Definition | Formula | Frequency | Target |
|--------|------------|---------|-----------|--------|
| Daily Active Users (DAU) | Unique users with at least one session in a day | Count of distinct user_ids with activity | Daily | ≥30 by Week 2 |
| Weekly Active Users (WAU) | Unique users with at least one session in a week | Count of distinct user_ids with activity | Weekly | ≥50 by Week 3 |
| Monthly Active Users (MAU) | Unique users with at least one session in a month | Count of distinct user_ids with activity | Monthly | ≥70 by end |
| Sessions per User | Average number of sessions per active user | Total sessions / DAU | Daily | ≥2.0 |
| Average Session Duration | Mean length of user sessions | Σ(session_end - session_start) / session_count | Daily | ≥3 minutes |
| Sessions per Day | Total sessions per day | Count of session_start events | Daily | ≥60 by Week 2 |
| Feature Adoption Rate | Percentage of users using key features | (Users using feature / DAU) × 100 | Weekly | Chat: ≥70%, Upload: ≥40%, Admin: ≥30% (for admins) |

### Performance Metrics
| Metric | Definition | Formula | Frequency | Target |
|--------|------------|---------|-----------|--------|
| Median Response Time | 50th percentile of API response times | Median of (response_timestamp - request_timestamp) | Hourly | ≤2.0 seconds |
| 95th Percentile Response Time | 95th percentile of API response times | 95th percentile of response times | Hourly | ≤5.0 seconds |
| Error Rate | Percentage of API requests resulting in errors | (Error requests / Total requests) × 100 | Hourly | <1% |
| Streaming Success Rate | Percentage of SSE streams completing without error | (Successful streams / Total streams) × 100 | Hourly | ≥95% |
| Document Upload Success | Percentage of document uploads completing ingestion | (Successful uploads / Total uploads) × 100 | Daily | ≥90% |
| Grounding Confidence | Average confidence score of grounded responses | Σ(confidence_score) / grounded_response_count | Daily | ≥0.75 |
| Unknown Question Rate | Percentage of queries returning fallback responses | (Fallback responses / Total queries) × 100 | Daily | ≤15% |
| Citation Usage Rate | Percentage of responses with at least one citation | (Responses with citations / Total responses) × 100 | Daily | ≥80% |

### System Health Metrics (Infrastructure)
| Metric | Definition | Collection Method | Frequency | Target |
|--------|------------|-------------------|-----------|--------|
| API Availability | Percentage of time API endpoint is responsive | HTTP health check success rate | 1 minute | ≥99.5% |
| Database CPU Usage | Average CPU utilization of PostgreSQL instance | pg_stat_activity / system metrics | 1 minute | <70% |
| Database Memory Usage | Memory utilization of PostgreSQL instance | pg_stat_activity / system metrics | 1 minute | <80% |
| Redis Memory Usage | Used memory as percentage of maxmemory | INFO memory | 1 minute | <80% |
| Qdrant Query Latency | Average latency for vector search queries | Internal metrics | 1 minute | <200ms |
| Worker Queue Depth | Number of pending ingestion tasks | Temporal workflow metrics | 1 minute | <50 |
| Disk Utilization | Percentage of disk space used on data volumes | df -h | Hourly | <80% |

### Content Metrics
| Metric | Definition | Formula | Frequency | Target |
|--------|------------|---------|-----------|--------|
| Total Documents Ingested | Count of successfully processed documents | Count of document_records with status=indexed | Daily | ≥50 by Week 1 |
| Documents per User | Average documents uploaded per active user | Total uploads / active_users | Weekly | ≥0.5 |
| Chunk per Document | Average number of text chunks per document | Total chunks / total_documents | Weekly | 50-200 |
| Language Distribution | Percentage of documents by language | (Docs in language / total_docs) × 100 | Weekly | English: ≥90% |
| Topic Coverage | Distribution of queries by academic discipline | Query classification via LLM | Weekly | Balanced across major disciplines |

## Analytics Implementation

### Event Tracking
Key user actions to be tracked as events:
- `user_login`: Successful authentication
- `query_submitted`: POST to /query or /query/stream
- `query_stream_start`: SSE connection initiated
- `query_stream_chunk`: Each SSE message sent
- `query_stream_end`: Stream completed (success/error/timeout)
- `document_upload_start`: POST to /admin/documents/upload
- `document_upload_success`: Upload processed and indexed
- `document_upload_failed`: Upload rejected or failed processing
- `document_deleted`: DELETE to /admin/documents/{id}
- `admin_dashboard_view`: GET to /admin/system or /admin/dashboard
- `settings_updated`: User modifies preferences

### Implementation Details
1. **Frontend Instrumentation:**
   - Use Zustand middleware to log actions
   - Wrap API calls with timing and error tracking
   - Track page views and component interactions
   - Send events via batched POST to /analytics/endpoint (internal)

2. **Backend Instrumentation:**
   - Middleware for request/response timing and status codes
   - Custom metrics for retrieval pipeline stages (embedding, search, reranking)
   - Generation service metrics (latency, token usage, fallback triggers)
   - Document processing pipeline milestones

3. **Metrics Collection:**
   - Prometheus exporter for application metrics
   - Node exporter for host-level metrics
   - Service-specific exporters (PostgreSQL, Redis, Qdrant, Temporal)
   - Grafana dashboards for visualization

### Dashboard Components
#### Executive Overview (Single Panel)
- Current DAU/WAU/MAU trend (sparkline)
- Average response time (gauge)
- Error rate (gauge)
- System availability (gauge)
- Grounding confidence (gauge)
- Unknown question rate (gauge)

#### Engagement Dashboard
- DAU/WAU/MAU over time (line chart)
- Sessions per user distribution (histogram)
- Session duration distribution (histogram)
- Feature adoption funnel (bar chart)
- User retention curve (cohort analysis)

#### Performance Dashboard
- Response time percentiles (line chart: p50, p90, p95, p99)
- Error rate breakdown by endpoint (stacked area)
- Streaming success rate (gauge + trend)
- Database performance (CPU, memory, connections)
- Redis hit rate and memory usage
- Qdrant query latency and vector count

#### Content & Quality Dashboard
- Documents ingested over time (bar chart)
- Queries per day (line chart)
- Grounding confidence distribution (histogram)
- Citation usage rate (trend line)
- Unknown question topics (word cloud or top 10 list)
- Language distribution (pie chart)

#### System Health Dashboard
- Host-level CPU, memory, disk, network (time series)
- Service-specific health indicators (color-coded status)
- Alert firing count and severity breakdown
- Worker queue depth and processing rate
- Disk usage by volume

## Reporting Cadence
- **Daily:** Automated email summary to beta team (key metrics, anomalies)
- **Weekly:** Comprehensive analytics report shared with stakeholders
- **Ad-hoc:** Dashboards accessible in real-time to beta team
- **Post-Beta:** Final analytics report included in release decision package

## Alerting Rules
- **Critical:** API availability <99% for 5 consecutive minutes
- **Warning:** Median response time >3 seconds for 10 minutes
- **Info:** Error rate >2% for 5 minutes
- **Critical:** Grounding confidence <0.5 for 30 minutes
- **Warning:** Unknown question rate >25% for 15 minutes
- **Info:** DAU drops >50% from previous day (excluding weekends)

## Success Criteria Alignment
These metrics directly feed into the BETA_SUCCESS_CRITERIA.md thresholds:
- Availability → API Availability
- Median Latency → Median Response Time
- Grounding ≥95% → Grounding Confidence ≥0.95 (note: adjusted for realism)
- Citation Accuracy → Citation Usage Rate ≥90% (adjusted)
- Unknown Questions ≤10% → Unknown Question Rate ≤10%
- User Satisfaction → From surveys (not analytics)

## Tools & Technologies
- **Instrumentation:** OpenTelemetry SDK (frontend/backend)
- **Backend Metrics:** Prometheus client libraries (Python/Node.js)
- **Frontend Metrics:** Custom event batching service
- **Storage:** Prometheus 2.x + Thanos for long-term storage
- **Visualization:** Grafana 9.x with Loki for log exploration
- **Alerting:** Prometheus Alertmanager with email/webhook integrations
- **Log Analysis:** Loki for structured log querying

## Assumptions & Limitations
1. Assumes stable baseline traffic during beta (no viral spikes)
2. Does not capture qualitative feedback (covered in surveys/interviews)
3. Performance metrics may be affected by external network conditions
4. User count assumes consistent login behavior (no shared accounts)
5. Content metrics assume representative sampling of academic domains

## Revision History
| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-07-07 | Analytics Lead | Initial creation |

---
*Next Steps: Implement instrumentation, validate data pipelines, pre-populate dashboards with test data.*