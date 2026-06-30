# Production Deployment

## 1. AWS Infrastructure Topology

```
                   [AWS Route 53]
                         |
                [Application Load Balancer]
                         |
           +-------------+-------------+
           |                           |
           v                           v
  [ECS Fargate API]            [ECS Ingestion worker]
  (Auto-scaling)               (Temporal task worker)
           |                           |
     +-----+-----+               +-----+-----+
     v           v               v           v
[PostgreSQL]  [Redis]     [Qdrant Cluster] [vLLM on Modal]
```

## 2. Ingestion Scaling Config
- Ingestion tasks run on separate ECS Fargate instances configured with 4 vCPUs and 16GB RAM to handle heavy PDF parsing via Marker.

## 3. Database Migration Procedures
1. Run Alembic migrations prior to deploying ECS API tasks.
2. If migrations fail, the deployment is rolled back automatically (Blue/Green Deployment).
