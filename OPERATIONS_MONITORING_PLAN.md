# Operations Monitoring Plan

## Overview
This document defines the operational monitoring strategy for the CampusAtlas V1 beta program. It outlines the key performance indicators (KPIs), monitoring tools, alerting procedures, and response protocols to ensure system health, availability, and performance throughout the beta period.

## Monitoring Goals
1. Ensure high system availability and reliability
2. Detect and resolve performance degradations quickly
3. Monitor resource utilization to prevent exhaustion
4. Provide real-time visibility into system health
5. Enable proactive incident response
6. Maintain compliance with service level objectives (SLOs)

## Monitoring Scope
The monitoring plan covers all components of the CampusAtlas stack:
- Frontend (Next.js application)
- Backend (FastAPI API)
- Database (PostgreSQL)
- Cache (Redis)
- Vector Database (Qdrant)
- Workflow Engine (Temporal)
- Embedding Model Service
- Generation Model Service (LiteLLM/Ollama)
- Infrastructure (Docker hosts, networking)
- Reverse Proxy (NGINX)

## Key Operational KPIs

### Availability Metrics
| KPI | Definition | Measurement Method | Target | Frequency |
|-----|------------|-------------------|--------|-----------|
| API Uptime | Percentage of time API endpoint is responsive | Synthetic transaction success rate | ≥99.5% | 1 minute |
| Partial Uptime | Percentage of time core functions work | Weighted avg of critical endpoint success | ≥99.0% | 1 minute |
| API Error Rate | Percentage of requests returning 5xx errors | (5xx requests / total requests) × 100 | <0.5% | 1 minute |
| Client Error Rate | Percentage of requests returning 4xx errors | (4xx requests / total requests) × 100 | <2.0% | 1 minute |
| Mean Time To Detect (MTTD) | Average time from issue onset to alert | Alert timestamp - issue start time | <2 minutes | Per incident |
| Mean Time To Recover (MTTR) | Average time from alert to service restoration | Recovery timestamp - alert timestamp | <15 minutes | Per incident |

### Performance Metrics
| KPI | Definition | Measurement Method | Target | Frequency |
|-----|------------|-------------------|--------|-----------|
| Median Response Time | 50th percentile of API response times | Histogram of request durations | ≤2.0 seconds | 1 minute |
| 95th Percentile Response Time | 95th percentile of API response times | Histogram of request durations | ≤5.0 seconds | 1 minute |
| 99th Percentile Response Time | 99th percentile of API response times | Histogram of request durations | ≤10.0 seconds | 1 minute |
| Streaming Latency | Time from request to first chunk | Time to first SSE byte | ≤1.5 seconds | 1 minute |
| Streaming Completeness | Percentage of streams delivering all chunks | (Completed streams / total streams) × 100 | ≥98% | 1 minute |
| Database Query Latency | Average query execution time | pg_stat_statements mean_time | ≤100ms | 1 minute |
| Cache Hit Ratio | Percentage of requests served from cache | (cache_hits / (cache_hits + cache_misses)) × 100 | ≥80% | 1 minute |
| Vector Search Latency | Average Qdrant search time | Internal metrics | ≤200ms | 1 minute |
| Embedding Generation Time | Average time to create embeddings | Internal metrics | ≤50ms per chunk | 1 minute |
| LLM Generation Time | Average time per token generated | Internal metrics | ≤50ms per token | 1 minute |

### Resource Utilization Metrics
| KPI | Definition | Measurement Method | Target | Frequency |
|-----|------------|-------------------|--------|-----------|
| CPU Utilization | Average CPU usage across all cores | Host-level metrics | <70% average, <90% peak | 1 minute |
| Memory Utilization | RAM usage as percentage of total | Host-level metrics | <80% average, <90% peak | 1 minute |
| Disk Utilization | Filesystem usage percentage | df -h monitoring | <80% average, <95% peak | 5 minutes |
| Disk I/O Utilization | Percentage of disk bandwidth used | iostat %util | <70% average | 1 minute |
| Network Utilization | Interface bandwidth usage | ifconfig/ethtool | <70% average | 1 minute |
| Redis Memory Usage | Used memory vs maxmemory | INFO memory | <80% | 1 minute |
| Redis Evictions | Keys evicted due to memory pressure | INFO evictions | 0 | 1 minute |
| PostgreSQL Connections | Active connection count | pg_stat_activity count | <80% of max_connections | 1 minute |
| PostgreSQL Cache Hit Ratio | Buffer cache effectiveness | pg_stat_database blk_hit ratio | ≥95% | 1 minute |
| Qdrant Memory Usage | Memory usage for vectors and index | Internal metrics | <80% allocated | 1 minute |
| Temporal Workflow Depth | Pending workflow tasks | Internal metrics | <50 | 1 minute |
| Docker Container Restarts | Frequency of unexpected restarts | docker events | <0.1% per hour | 1 minute |

### Business-Level Metrics
| KPI | Definition | Measurement Method | Target | Frequency |
|-----|------------|-------------------|--------|-----------|
| Daily Active Users (DAU) | Unique users with activity in a day | Authenticated session count | ≥30 by Week 2 | Daily |
| Failed Logins | Rate of authentication failures | /auth/login 4xx responses | <5% of attempts | 1 minute |
| Document Upload Success | Percentage of uploads completing processing | Successful / total uploads | ≥90% | Daily |
| Unknown Question Rate | Percentage of queries returning fallback | Fallback responses / total queries | ≤15% | Daily |
| Grounding Confidence | Average confidence score of answers | Σ(confidence) / answer count | ≥0.75 | Daily |
| Citation Usage Rate | Percentage of responses with citations | Responses with citations / total responses | ≥80% | Daily |

## Monitoring Tools & Architecture

### Data Collection
- **Infrastructure Metrics:** Node Exporter (CPU, memory, disk, network, filesystem)
- **Application Metrics:** Prometheus client libraries (custom business and performance metrics)
- **Database Metrics:** 
  - PostgreSQL: PostgreSQL Exporter + pg_stat_statements
  - Redis: Redis Exporter
  - Qdrant: Custom exporter or native metrics endpoint
  - Temporal: Temporal metrics endpoint
- **Logs:** 
  - Application logs via Loki agent (Promtail)
  - System logs via journald
  - Docker daemon logs
- **Synthetic Transactions:** 
  - Blackbox Exporter for HTTP/HTTPS probing
  - Custom Python scripts for complex user journeys

### Storage & Retention
- **Prometheus:** 
  - Raw metrics: 15-day retention
  - Downsampled: 90-day retention for capacity planning
- **Logs (Loki):** 30-day retention
- **Traces:** Not implemented for V1 (future consideration)

### Visualization & Alerting
- **Grafana:** Primary dashboard interface
  - Pre-built dashboards for each service
  - Custom business metrics dashboard
  - Executive operations overview
- **Alertmanager:** 
  - Routes alerts to appropriate channels
  - Inhibits alerts during maintenance windows
  - Implements alert grouping and deduplication
- **Notification Channels:**
  - Critical: PagerDuty + SMS
  - Warning: Slack #campusatlas-alerts
  - Info: Email distribution list

## Alerting Strategy

### Alert Severity Levels
- **Critical (PagerDuty + SMS):** 
  - System-wide outage
  - API availability <99% for 5 minutes
  - Median response time >5 seconds for 10 minutes
  - Disk utilization >95% on critical volumes
  - Database unavailable
  - Redis unavailable
- **Warning (Slack + Email):**
  - API availability 99-99.5% for 15 minutes
  - Median response time 3-5 seconds for 15 minutes
  - Error rate >1% for 10 minutes
  - Resource utilization >85% for 15 minutes
  - Grounding confidence <0.6 for 30 minutes
  - Unknown question rate >25% for 15 minutes
- **Info (Email only):**
  - Resource utilization 75-85% for 30 minutes
  - DAU drop >40% from previous day
  - New admin user created
  - Backup success/failure
  - Certificate expiration <30 days

### Alert Management
- **Silencing:** Planned maintenance windows can silence alerts
- **Inhibition:** Critical alerts inhibit warnings for same symptom
- **Grouping:** Similar alerts grouped to reduce noise
- **Escalation:** 
  - Level 1: On-call engineer (immediate)
  - Level 2: Team lead (after 5 minutes)
  - Level 3: Manager (after 15 minutes)

## Incident Response Procedure

### Detection
1. Alert triggers in Alertmanager
2. Notification sent via configured channels
3. On-call engineer acknowledges in PagerDuty/Slack

### Triage
1. Engineer visits Grafana dashboard for affected service
2. Checks related logs in Loki/Grafana Explore
3. Verifies if issue is user-impacting (synthetic transaction)
4. Determines if immediate action is required

### Response
1. **Immediate Actions (0-5 minutes):**
   - Check service logs for obvious errors
   - Verify resource utilization (CPU, memory, disk)
   - Check dependent services (database, cache, etc.)
   - Consider restarting affected service if safe
2. **Investigation (5-20 minutes):**
   - Examine metrics trends for root cause
   - Check recent deployments or configuration changes
   - Review logs for error patterns
   - Consult runbook for known issues
3. **Resolution (20+ minutes):**
   - Apply fix (configuration change, restart, scaling)
   - Verify synthetic transactions return to healthy
   - Monitor for recurrence
   - Document incident in postmortem template

### Communication
- **Internal:** Status updates in #campusatlas-warroom Slack channel
- **Stakeholders:** Hourly email updates during major incidents
- **Users:** Status page updates for user-impacting incidents
- **Post-Incident:** Blameless postmortem within 48 hours

## Capacity Planning
- **Baseline:** Establish normal operating ranges during first week of beta
- **Trending:** Weekly review of resource utilization trends
- **Forecasting:** Simple linear projection for 4-week beta duration
- **Scaling Triggers:**
  - CPU >80% sustained for 1 hour → consider vertical scaling
  - Memory >85% sustained → investigate memory leaks or scale
  - Disk >80% projected to reach 95% within 3 days → cleanup or expand
  - Connection pools >80% sustained → consider pool size increase

## Health Checks
### Synthetic Transaction Monitors
- **Basic Health:** GET /health every 30 seconds
- **Full Auth Journey:** 
  1. POST /auth/login with test credentials
  2. Store JWT
  3. GET /auth/me
  4. POST /query with simple test question
  5. Validate response structure
  Every 5 minutes
- **Streaming Test:** 
  - POST /query/stream and validate SSE connection
  Every 5 minutes
- **Admin Functions:** 
  - POST /admin/documents/upload with small test file
  - Validate upload success
  Every 15 minutes
- **Database Connectivity:** 
  - Simple SELECT 1 query via backend health endpoint
  Every 30 seconds
- **Cache Health:** 
  - Redis PING via backend health endpoint
  Every 30 seconds
- **Vector DB Health:** 
  - Qdrant /health endpoint
  Every 30 seconds
- **Workflow Engine Health:** 
  - Temporal gRPC health probe
  Every 30 seconds

## Logging Strategy
### Log Levels
- **ERROR:** System errors requiring immediate attention
- **WARN:** Potentially harmful situations
- **INFO:** General operational events
- **DEBUG:** Detailed diagnostic information (disabled in prod)
- **TRACE:** Extremely detailed profiling (disabled)

### Log Fields
All JSON logs include:
- `timestamp`: ISO 8601 UTC timestamp
- `level`: Log level (error, warn, info, debug)
- `service`: Service name (frontend, backend, worker, etc.)
- `trace_id`: Distributed tracing identifier (from header)
- `span_id`: Current span identifier
- `user_id`: Pseudonymized user identifier (when available)
- `request_id`: Unique request identifier
- `endpoint`: API endpoint accessed
- `method`: HTTP method
- `status_code`: HTTP response status
- `duration_ms`: Request processing time in milliseconds
- `message`: Human-readable log message
- `metadata`: Service-specific key-value pairs

### Log Sampling
- **Error logs:** 100% retention
- **Warn logs:** 100% retention
- **Info logs:** 50% sampling to control volume
- **Debug/Trace:** Not enabled in production

## Backup Monitoring
- **Backup Success:** Verify backup scripts completed without errors
- **Backup Validation:** 
  - PostgreSQL: pg_restore --list to verify dump integrity
  - Qdrant: Snapshot verification via API
  - Redis: Dump file size and basic validation
  - Uploads: File count and size comparison
- **Backup Alerting:** 
  - Failure: Immediate critical alert
  - Success: Daily info report
  - Stale backup (>25 hours): Warning alert

## Security Monitoring
- **Failed Login Brute Force:** >10 failures from same IP in 5 minutes → warning
- **Privilege Escalation Attempts:** Non-admin accessing admin endpoints → critical
- **SQL Injection Patterns:** Detection via WAF/log analysis → critical
- **File Upload Abuse:** Attempted upload of blocked file types → warning
- **Rate Limit Hits:** Frequent hitting of rate limits → info (may indicate abuse or misconfiguration)

## Reporting Cadence
- **Real-Time:** Grafana dashboards accessible to operations team
- **Hourly:** Status checks during business hours
- **Daily:** 
  - Operations summary email (key metrics, incidents, alerts)
  - Backup verification report
- **Weekly:** 
  - Trend analysis report (resource utilization, performance)
  - Incident summary and prevention actions
  - Capacity planning update
- **Post-Beta:** 
  - Comprehensive operations report included in release decision package
  - Lessons learned document for production operations

## Roles & Responsibilities
- **On-Call Engineer (Primary):** 
  - First responder to alerts
  - Performs initial triage and basic remediation
  - Escalates when needed
- **On-Call Engineer (Secondary):** 
  - Backup responder if primary unavailable
  - Assists primary during major incidents
- **SRE Team Lead:** 
  - Oversees incident response
  - Authorizes major changes during incidents
  - Conducts postmortem follow-up
- **Application Support (Backend/Frontend):** 
  - Consulted for application-specific issues
  - Assists with code-level remediation
- **Database Admin:** 
  - Consulted for database performance/issues
  - Assist with query optimization and tuning
- **Infrastructure Engineer:** 
  - Consulted for host/networking issues
  - Assist with container/orchestration problems
- **Security Officer:** 
  - Consulted for security-related alerts
  - Assists with incident investigation if breach suspected

## Tools & Versions
- **Prometheus:** v2.49.1
- **Grafana:** v10.2.2
- **Alertmanager:** v0.27.0
- **Node Exporter:** v1.7.0
- **Loki:** v2.9.1
- **Promtail:** v2.9.1
- **PostgreSQL Exporter:** v0.15.0
- **Redis Exporter:** v1.55.0
- **Blackbox Exporter:** v0.24.0
- **Docker:** v24.0.7
- **cAdvisor:** v0.48.0

## Assumptions & Dependencies
1. Stable network connectivity between monitoring targets and Prometheus server
2. Sufficient resource allocation for monitoring stack (estimated: 2 vCPU, 4GB RAM)
3. Accurate system clocks (NTP synchronization across all hosts)
4. Adequate disk space for metrics and log retention (estimated: 50GB for 30-day retention)
5. External notification services (PagerDuty, Slack, SMTP) accessible from monitoring network
6. Beta environment isolated from production monitoring to avoid alert fatigue

## Revision History
| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-07-07 | Operations Lead | Initial creation |

---
*Next Steps: Deploy monitoring stack to beta environment, configure alert routing, validate synthetic transactions, conduct fire drill exercise.*