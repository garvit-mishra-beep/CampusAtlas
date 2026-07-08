# Installation Guide

## Version 1.0.0
## Last Updated: 2026-08-06

# Table of Contents
1. [Introduction](#1-introduction)
2. [System Requirements](#2-system-requirements)
3. [Pre-Installation Checklist](#3-pre-installation-checklist)
4. [Installation Steps](#4-installation-steps)
5. [Post-Installation Configuration](#5-post-installation-configuration)
6. [Verification and Testing](#6-verification-and-testing)
7. [Troubleshooting](#7-troubleshooting)
8. [Upgrading from Previous Versions](#8-upgrading-from-previous-versions)
9. [Uninstallation](#9-uninstallation)
10. [Appendix: Reference Configurations](#10-appendix-reference-configurations)

---

## 1. Introduction

This guide provides step-by-step instructions for installing CampusAtlas v1.0.0 in a production environment. It covers system requirements, installation procedures, configuration, and verification.

### 1.1 Scope
This guide applies to fresh installations of CampusAtlas v1.0.0 on supported operating systems and infrastructures. It does not cover upgrades from previous versions (see Section 8).

### 1.2 Audience
- System administrators
- DevOps engineers
- IT personnel responsible for deploying CampusAtlas
- Anyone with administrative access to the target infrastructure

### 1.3 Installation Overview
CampusAtlas is designed to be installed using Docker Compose for ease of deployment and consistency across environments. The installation involves:
1. Provisioning infrastructure (servers, storage, network)
2. Installing dependencies (Docker, Docker Compose)
3. Configuring environment variables and secrets
4. Deploying the Docker stack
5. Performing post-installation configuration and verification

### 1.4 Supported Platforms
- **Operating Systems:** Ubuntu 22.04 LTS, CentOS Stream 9, RHEL 9
- **Virtualization:** Compatible with major hypervisors (VMware, Hyper-V, KVM)
- **Cloud:** AWS, Azure, GCP (using managed Kubernetes or VMs)
- **On-Premises:** Bare metal or virtual machines

---

## 2. System Requirements

### 2.1 Hardware Requirements
| Component | Minimum | Recommended | Notes |
|-----------|---------|-------------|-------|
| **CPU** | 4 cores | 8+ cores | Based on expected concurrent users |
| **Memory** | 8 GB RAM | 16+ GB RAM | Adjust based on usage patterns |
| **Storage** | 100 GB SSD | 500+ GB SSD | SSD recommended for performance |
| **Network** | 1 Gbps | 10 Gbps | For internal communication and user access |
| **GPU** | Not required | N/A | CPU-based embeddings used by default |

### 2.2 Software Requirements
| Component | Version | Notes |
|-----------|---------|-------|
| **Docker Engine** | 24.0 or later | Community Edition or Enterprise Edition |
| **Docker Compose** | v2.20 or later | Included with Docker Desktop or standalone |
| **Operating System** | Linux kernel 5.10+ | With cgroups v2 support |
| **Web Browser** | Chrome/Firefox/Safari/Edge latest | For accessing the application |
| **Dependencies** | See Section 10.1 | Automatically pulled via Docker images |

### 2.3 Network Requirements
- **Ports:** 
  - 80 (HTTP) - Redirects to 443
  - 443 (HTTPS) - Main user access
  - 22 (SSH) - Administrative access (optional)
  - 9090 (Prometheus) - Internal monitoring (optional, can be firewalled)
  - 3000 (Grafana) - Internal monitoring (optional)
- **Firewall:** Must allow inbound traffic on ports 80 and 443
- **DNS:** A record pointing to the load balancer or direct IP
- **Load Balancer:** Recommended for high availability (not required for single-node)
- **SSL/TLS:** Valid certificate required for production (see Section 5.2)

### 2.4 Dependencies and External Services
CampusAtlas relies on the following external services (provided as Docker containers in the stack):
- **PostgreSQL:** 16-alpine (for metadata and user data)
- **Redis:** 7-alpine (for caching and rate limiting)
- **Qdrant:** v1.10.0 (vector database for embeddings)
- **Temporal:** auto-setup:1.23.0 (workflow engine for document processing)
- **Embedding Model:** SentenceTransformer (BAAI/bge-large-en-v1.5) - bundled in backend
- **Generation Model:** LiteLLM client connecting to external LLM (Ollama/OpenAI/etc.)

Note: The generation model requires access to an external LLM service. By default, it is configured to use Ollama running on the host machine. See Section 5.3 for configuration options.

---

## 3. Pre-Installation Checklist

Before beginning the installation, verify the following:

### 3.1 Infrastructure Preparation
- [ ] Provision servers meeting hardware requirements
- [ ] Ensure static IP addresses or DHCP reservations
- [ ] Configure hostname and DNS A record
- [ ] Verify time synchronization (NTP) is configured and working
- [ ] Confirm adequate storage space (ssd recommended)
- [ ] Verify network connectivity and firewall rules
- [ ] Install operating system with latest security updates
- [ ] Create non-root user with sudo privileges for installation account with sudo access
- [ ] Disable root SSH login if using key-based authentication
- [ ] Set up monitoring and alerting infrastructure (if external)

### 3.2 Software Installation
- [ ] Install Docker Engine per official documentation
- [ ] Install Docker Compose (v2+)
- [ ] Verify Docker daemon is running: `sudo systemctl status docker`
- [ ] Add installation user to docker group: `sudo usermod -aG docker $USER`
- [ ] Log out and back in for group membership to take effect
- [ ] Test Docker installation: `docker run --rm hello-world`

### 3.3 Security Preparations
- [ ] Generate strong passwords for all services (see Section 4.1)
- [ ] Obtain or generate SSL/TLS certificate for your domain
- [ ] Configure firewall to restrict access to necessary ports
- [ ] Set up SSH key-based authentication for administrative access
- [ ] Consider installing fail2ban or similar intrusion prevention
- [ ] Configure automatic security updates for OS packages
- [ ] Set up log aggregation and remote syslog (if desired)

### 3.4 Information Gathering
Collect the following information before starting:
- ▶️ Fully qualified domain name (FQDN) for CampusAtlas (e.g., atlas.university.edu)
- ▶️ SSL/TLS certificate and private key (PEM format)
- ▶️ Administrative email for system notifications
- ▶️ University directory service connection details (LDAP/AD) if using SSO
- ▶️ External LLM service endpoint and credentials (if not using bundled Ollama)
- ▶️ Backup storage location and credentials (if using external storage)
- ▶️ Monitoring endpoint URLs (Prometheus, Grafana) if external

---

## 4. Installation Steps

### 4.1 Obtain the Installation Package
CampusAtlas v1.0.0 is distributed as a Git repository. Clone it to your installation server:

```bash
# Create installation directory
sudo mkdir -p /opt/campusatlas
sudo chown $USER:$USER /opt/campusatlas
cd /opt/campusatlas

# Clone the repository
git clone https://github.com/university/campusatlas.git .
# Or, if using a private repository:
# git clone https://git.university.edu/platform/campusatlas.git .

# Checkout the release tag
git checkout v1.0.0
```

### 4.2 Prepare Environment Files
Navigate to the infrastructure directory and prepare the required environment files:

```bash
cd infrastructure

# Copy template environment files
cp env/backend.env.template backend.env
cp env/compose.env.template .env

# Edit .env with infrastructure-level secrets
nano .env
```

Edit `.env` with the following values (replace placeholders with actual values):

```env
# =============================================================================
# CampusAtlas V1 — Docker Compose Environment Variables
# =============================================================================

# ==================== PostgreSQL ====================
POSTGRES_PASSWORD=your_strong_postgres_password_here
POSTGRES_USER=campusatlas
POSTGRES_DB=campusatlas

# ==================== Redis ====================
REDIS_PASSWORD=your_strong_redis_password_here

# ==================== Temporal ====================
TEMPORAL_PG_USER=campusatlas
TEMPORAL_PG_PASSWORD=your_strong_temporal_postgres_password_here
```

Save and exit the editor.

Now edit `backend.env` with application-level secrets:

```bash
cd env
nano backend.env
```

Edit `backend.env` with the following values:

```env
# =============================================================================
# CampusAtlas V1 — Backend Environment Variables
# =============================================================================

# ==================== Database ====================
DATABASE_URL=postgresql://campusatlas:your_strong_postgres_password_here@postgres:5432/campusatlas

# ==================== Cache ====================
REDIS_URL=redis://:your_strong_redis_password_here@redis:6379/0

# ==================== Vector Database ====================
QDRANT_URL=http://qdrant:6333
# QDRANT_API_KEY= (optional, if using Qdrant Cloud or authenticated instance)

# ==================== Workflow Engine ====================
TEMPORAL_HOST=temporal:7233
TEMPORAL_TASK_QUEUE=ingestion-tasks

# ==================== Security ====================
# Generate with: openssl rand -hex 32
JWT_SECRET=your_64_hex_character_jwt_secret_here
JWT_ALGORITHM=HS256
JWT_EXPIRY_MINUTES=60

# ==================== Admin Bootstrap ====================
ADMIN_USERNAME=admin
# ADMIN_PASSWORD_HASH= (will be generated on first boot if empty)

# ==================== CORS ====================
CORS_ORIGINS=https://your-domain.com

# ==================== LLM / Generation ====================
GENERATION_MODEL=ollama/gemma3:4b
GENERATION_API_BASE=http://host.docker.internal:11434  # For Docker Desktop or custom Ollama host
# GENERATION_API_KEY= (if using external LLM API like OpenAI)
GENERATION_TEMPERATURE=0.1
GENERATION_MAX_TOKENS=1000

# ==================== Grounding ====================
GROUNDING_THRESHOLD=0.7

# ==================== File Upload ====================
MAX_UPLOAD_SIZE=52428800  # 50 MB in bytes
# ALLOWED_EXTENSIONS=pdf,docx,txt
```

Important Notes:
- The `JWT_SECRET` must be a 64-character hexadecimal string. Generate it with: `openssl rand -hex 32`
- If using an external LLM service (not Ollama), set `GENERATION_API_BASE` to the service endpoint and provide `GENERATION_API_KEY` if required.
- For production, ensure `CORS_ORIGINS` matches your actual domain.

Save and exit the editor.

### 4.3 Prepare SSL/TLS Certificate
Place your SSL/TLS certificate and private key in the nginx SSL directory:

```bash
# Create SSL directory if it doesn't exist
sudo mkdir -p /opt/campusatlas/infrastructure/nginx/ssl
sudo chown $USER:$USER /opt/campusatlas/infrastructure/nginx/ssl

# Copy your certificate and key
cp /path/to/your/domain.crt /opt/campusatlas/infrastructure/nginx/ssl/
cp /path/to/your/domain.key /opt/campusatlas/infrastructure/nginx/ssl/

# Set appropriate permissions
chmod 600 /opt/campusatlas/infrastructure/nginx/ssl/domain.key
chmod 644 /opt/campusatlas/infrastructure/nginx/ssl/domain.crt
```

If you don't have a certificate yet, you can generate a self-signed certificate for testing (NOT recommended for production):

```bash
# Generate self-signed certificate (for testing only)
sudo openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout /opt/campusatlas/infrastructure/nginx/ssl/domain.key \
  -out /opt/campusatlas/infrastructure/nginx/ssl/domain.crt \
  -subj "/C=US/ST=State/L=City/O=Organization/CN=atlas.university.edu"
```

### 4.4 Start the Services
With the environment files configured and certificates in place, start the Docker stack:

```bash
# Navigate back to infrastructure directory if not already there
cd /opt/campusatlas/infrastructure

# Pull the latest images (optional but recommended)
docker-compose pull

# Start all services in detached mode
docker-compose up -d

# Verify services are starting
docker-compose ps
```

You should see output similar to:
```
NAME                         COMMAND                  SERVICE             STATUS              PORTS
campusatlas-nginx            "/docker-entrypoint.…"   nginx               healthy             0.0.0.0:80->80/tcp, 0.0.0.0:443->443/tcp
campusatlas-frontend         "/docker-entrypoint.…"   frontend            healthy             0.0.0.0:3000->3000/tcp
campusatlas-backend          "/docker-entrypoint.…"   backend             healthy             0.0.0.0:8000->8000/tcp
campusatlas-worker           "/docker-entrypoint.…"   worker              healthy
campusatlas-postgres         "docker-entrypoint.s…"   postgres            healthy             0.0.0.0:5432->5432/tcp
campusatlas-redis            "docker-entrypoint.s…"   redis               healthy             0.0.0.0:6379->6379/tcp
campusatlas-qdrant           "/docker-entrypoint.…"   qdrant              healthy             0.0.0.0:6333->6333/tcp, 0.0.0.0:6334->6334/tcp
campusatlas-temporal         "/docker-entrypoint.…"   temporal            healthy             0.0.0.0:7233->7233/tcp
campusatlas-temporal-ui      "/docker-entrypoint.…"   temporal-ui         healthy             0.0.0.0:8080->8080/tcp
```

### 4.5 Wait for Initialization
The services may take a few minutes to fully initialize, especially the first time:
- Database migrations run automatically on backend startup
- Embedding model is loaded into memory (may take 1-2 minutes)
- Temporal workflow engine initializes
- Frontend builds and serves the application

You can monitor the logs to see when services are ready:

```bash
# Follow logs for all services
docker-compose logs -f

# Or follow specific service logs
docker-compose logs -f backend
docker-compose logs -f frontend
```

Look for these indicators of readiness:
- Backend: "Uvicorn running on http://0.0.0.0:8000"
- Frontend: "Ready in [time] seconds"
- Worker: "Worker started, connected to temporal service"
- All services should report "healthy" in `docker-compose ps`

### 4.6 Verify Installation
Once all services show as healthy, verify the installation by accessing the application:

1. Open a web browser and navigate to: https://your-domain.com
2. You should see the CampusAtlas login page
3. Test login with the bootstrap admin account:
   - Username: admin
   - Password: The system will have generated a random password on first boot
   - To retrieve the generated password, check the backend logs:
     ```bash
     docker-compose logs backend | grep "Generated admin password"
     ```
   - Alternatively, you can set a known password by defining `ADMIN_PASSWORD_HASH` in backend.env before starting (see Section 5.1)

---

## 5. Post-Installation Configuration

### 5.1 Setting the Admin Password
If you did not set `ADMIN_PASSWORD_HASH` in backend.env before first boot, the system generated a random password. To set a known password:

1. ▶️ Generate a bcrypt hash of your desired password:
   ```bash
   # Install htpasswd if not available (for bcrypt)
   sudo apt-get install -y apache2-utils  # Debian/Ubuntu
   # OR
   sudo yum install -y httpd-tools  # RHEL/CentOS
   
   # Generate hash
   htpasswd -nbB admin your_desired_password | cut -d: -f2
   ```
   Example output: `$2y$05$examplehash....`

2. ▶️ Edit backend.env and set:
   ```env
   ADMIN_PASSWORD_HASH=$2y$05$examplehash....
   ```

3. ▶️ Restart the backend service to apply the change:
   ```bash
   cd /opt/campusatlas/infrastructure
   docker-compose restart backend
   ```

4. ▶️ Verify you can log in with the new password.

### 5.2 Configuring SSL/TLS for Production
If you used a self-signed certificate for testing, replace it with a valid certificate from a trusted Certificate Authority (CA):

1. ▶️ Obtain certificate and private key from your CA (Let's Encrypt, commercial CA, or internal PKI)
2. ▶️ Place them in `/opt/campusatlas/infrastructure/nginx/ssl/` as `domain.crt` and `domain.key`
3. ▶️ Ensure proper permissions: `chmod 600 domain.key`, `chmod 644 domain.crt`
4. ▶️ Reload NGINX to apply the new certificate:
   ```bash
   docker-compose exec nginx nginx -s reload
   ```

### 5.3 Configuring the Generation Model (LLM)
By default, CampusAtlas is configured to use Ollama running on the host machine. You have several options:

#### Option 1: Using Ollama on Host (Default)
- ▶️ Install Ollama on the host machine: https://ollama.com/download
- ▶️ Pull the required model: `ollama pull gemma3:4b`
- ▶️ Ensure Ollama is accessible at `http://host.docker.internal:11434` from within the Docker network
- ▶️ No changes needed to backend.env if using default settings

#### Option 2: Using External LLM API (OpenAI, Anthropic, etc.)
- ▶️ Set `GENERATION_MODEL` to the appropriate model identifier (e.g., `openai/gpt-3.5-turbo`)
- ▶️ Set `GENERATION_API_BASE` to the API endpoint (e.g., `https://api.openai/v1`)
- ▶️ Set `GENERATION_API_KEY` to your API key
- ▶️ Adjust `GENERATION_TEMPERATURE` and `GENERATION_MAX_TOKENS` as needed
- ▶️ Example for OpenAI GPT-3.5-Turbo:
  ```env
  GENERATION_MODEL=openai/gpt-3.5-turbo
  GENERATION_API_BASE=https://api.openai/v1
  GENERATION_API_KEY=sk-your-openai-api-key-here
  GENERATION_TEMPERATURE=0.1
  GENERATION_MAX_TOKENS=1000
  ```

#### Option 3: Using Self-Hosted LLM Server
- ▶️ Deploy your LLM inference server (e.g., vLLM, text-generation-inference)
- ▶️ Set `GENERATION_API_BASE` to your server's URL
- ▶️ Set `GENERATION_MODEL` to the model identifier expected by your server
- ▶️ Provide `GENERATION_API_KEY` if your server requires authentication

### 5.4 Configuring Email Notifications
CampusAtlas can send email notifications for password resets, system alerts, etc.:

1. ▶️ Access the admin portal at https://your-domain.com/admin
2. ▶️ Navigate to Settings → Notifications → Email
3. ▶️ Configure SMTP settings:
   - **SMTP Host:** Your SMTP server hostname
   - **SMTP Port:** Usually 587 (TLS) or 465 (SSL)
   - **SMTP Username:** Authentication username
   - **SMTP Password:** Authentication password
   - **SMTP Security:** TLS or SSL
   - **From Email:** Address that appears as sender (e.g., noreply@your-domain.com)
   - **From Name:** Display name (e.g., CampusAtlas System)
4. ▶️ Test the configuration using the "Send Test Email" button
5. ▶️ Save changes

### 5.5 Setting Up External Monitoring (Optional)
If you want to use external Prometheus/Grafana instances instead of the bundled ones:

1. ▶️ Disable the bundled monitoring stack in docker-compose.prod.yml:
   - Comment out the `prometheus`, `grafana` services
   - Remove ports exposure for 9090 and 3000 if not needed internally
2. ▶️ Configure your external Prometheus to scrape the CampusAtlas metrics endpoint:
   - Target: `http://backend:8000/metrics` (from within Docker network)
   - Or, if exposing metrics externally: `http://your-domain.com/metrics` (requires additional nginx config)
3. ▶️ Set up alerting rules in your external Alertmanager
4. ▶️ Point Grafana to your external Prometheus data source

### 5.6 Enabling SSO (SAML/OIDC)
To configure single sign-on with your university's identity provider:

1. ▶️ Access the admin portal
2. ▶️ Navigate to Settings → Authentication → SSO
3. ▶️ Choose SAML or OIDC (OpenID Connect)
4. ▶️ Provide the required metadata:
   - For SAML: Identity Provider SSO URL, Entity ID, and Public Certificate
   - For OIDC: Issuer URL, Client ID, Client Secret
5. ▶️ Configure attribute mapping to map directory attributes to CampusAtlas roles
6. ▶️ Test the connection using the "Test SAML/OIDC" button
7. ▶️ Enable SSO and optionally set as default authentication method
8. ▶️ Ensure users have the appropriate directory attributes for role assignment

---

## 6. Verification and Testing

### 6.1 Smoke Tests
Perform these basic tests to verify the installation is working correctly:

#### 6.1.1 Application Access
- ▶️ Navigate to https://your-domain.com in a web browser
- ▶️ Verify the login page loads correctly
- ▶️ Check for certificate warnings (should be none for valid CA certificate)

#### 6.1.2 Authentication
- ▶️ Log in with the admin account (username: admin, password: set in Section 5.1)
- ▶️ Verify you are redirected to the admin dashboard
- ▶️ Check that the user menu shows your username

#### 6.1.3 Core Functionality
- ▶️ From the admin dashboard, navigate to Documents → Upload Document
- ▶️ Upload a small test PDF file (less than 1 MB)
- ▶️ Verify the upload succeeds and shows as "Indexed" after processing
- ▶️ Navigate to the main interface (click the CampusAtlas logo)
- ▶️ Enter a test query related to the uploaded document
- ▶️ Verify a response is generated with citations
- ▶️ Click on a citation to view the source excerpt

#### 6.1.4 API Access
- ▶️ Test the health endpoint: `curl -s https://your-domain.com/health` should return `{"status":"ok"}`
- ▶️ Test the metrics endpoint: `curl -s https://your-domain.com/metrics` should return Prometheus-formatted metrics
- ▶️ Test the admin health endpoint: `curl -s -H "Authorization: Bearer <your_jwt_token>" https://your-domain.com/admin/system/health` should return dependency status

#### 6.1.5 Email Notifications (if configured)
- ▶️ Trigger a password reset for a test user
- ▶️ Verify the reset email is received
- ▶️ Test login with the reset password

### 6.2 Performance Baseline
Run these tests to establish a performance baseline:

#### 6.2.1 Response Time Test
- ▶️ Use a tool like `wrk` or `ab` to send concurrent requests to the `/query` endpoint
- ▶️ Example with `wrk`:
  ```bash
  wrk -t12 -c40 -d30s --latency \
    -H "Authorization: Bearer <jwt_token>" \
    -H "Content-Type: application/json" \
    --body '{"question":"What is the capital of France?"}' \
    https://your-domain.com/query
  ```
- ▶️ Monitor latency metrics in the admin dashboard or via Prometheus
- ▶️ Target: Median response time ≤2 seconds, 95th percentile ≤5 seconds

#### 6.2.2 Concurrent User Test
- ▶️ Simulate multiple users logging in and making queries
- ▶️ Use a tool like Locust or JMeter for more realistic scenarios
- ▶️ Target: System should handle 50 concurrent users with <1% error rate

#### 6.2.3 Resource Utilization Check
- ▶️ Monitor CPU, memory, disk, and network usage during load tests
- ▶️ Target: No single resource should consistently exceed 80% utilization
- ▶️ Watch for swap usage or OOM killer events

### 6.3 Security Verification
Perform these basic security checks:

#### 6.3.1 SSL/TLS Configuration
- ▶️ Use SSL Labs' SSL Test (https://www.ssllabs.com/ssltest/) to verify your certificate configuration
- ▶️ Target: Grade A or better
- ▶️ Check for protocol support (should disable SSLv2, SSLv3, TLSv1.0, TLSv1.1)
- ▶️ Verify strong cipher suites are prioritized

#### 6.3.2 Authentication Security
- ▶️ Test that invalid credentials are rejected
- ▶️ Test that valid credentials work
- ▶️ Test password reset flow
- ▶️ Check that session cookies are secure and HTTPOnly
- ▶️ Verify that passwords are not logged in plaintext

#### 6.3.3 Input Validation
- ▶️ Test that SQL injection attempts are blocked
- ▶️ Test that XSS attempts in queries are sanitized
- ▶️ Test that file uploads block executable files
- ▶️ Verify that file size limits are enforced

#### 6.3.4 Information Disclosure
- ▶️ Check that error messages do not reveal stack traces or internal details
- ▶️ Verify that directory listing is disabled
- ▶️ Confirm that sensitive files (like .env) are not accessible via web

---

## 7. Troubleshooting

### 7.1 Installation Issues

#### 7.1.1 Docker Containers Fail to Start
- ▶️ Check logs: `docker-compose logs <service_name>`
- ▶️ Common causes:
  - Incorrect environment variables (especially passwords with special characters)
  - Missing dependencies (e.g., host.docker.internal not resolvable for Ollama)
  - Insufficient resources (memory allocation failed)
  - Port conflicts (another service using 80/443)
- ▶️ Solution: Fix environment variables, restart Docker daemon, or change ports

#### 7.1.2 Cannot Access Application via Browser
- ▶️ Verify NGINX is healthy: `docker-compose ps` shows nginx as healthy
- ▶️ Check firewall: Ensure ports 80 and 443 are open
- ▶️ Verify DNS: `nslookup your-domain.com` returns correct IP
- ▶️ Test locally: `curl -I http://localhost` should return HTTP 200 or redirect to HTTPS
- ▶️ Check NGINX error logs: `docker-compose logs nginx`
- ▶️ Solution: Fix DNS, firewall, or NGINX configuration

#### 7.1.3 Database Connection Failures
- ▶️ Check backend logs for connection errors
- ▶️ Verify PostgreSQL service is healthy
- ▶️ Check network connectivity between backend and postgres containers
- ▶️ Validate DATABASE_URL in backend.env
- ▶️ Solution: Correct credentials, restart postgres service, or check Docker network

#### 7.1.4 Qdrant Connection Issues
- ▶️ Check backend logs for Qdrant connection errors
- ▶️ Verify Qdrant service is healthy and listening on port 6333
- ▶️ Test connection from backend container: 
  ```bash
  docker-compose exec backend curl -s http://qdrant:6333/health
  ```
- ▶️ Solution: Restart Qdrant service, check Docker network, or verify.firewall rules between containers

#### 7.1.5 Generation Model (LLM) Connection Failures
- ▶️ Check backend logs for LLM connection errors
- ▶️ If using Ollama:
  - Verify Ollama is running on host: `systemctl status ollama` (Linux) or check Ollama app
  - Test accessibility from backend container: 
    ```bash
    docker-compose exec backend curl -s http://host.docker.internal:11434/api/version
    ```
  - Ensure the required model is pulled: `ollama list`
- ▶️ If using external API:
  - Verify API key and endpoint are correct
  - Test connectivity from backend container
  - Check rate limits or authentication errors
- ▶️ Solution: Fix LLM service availability, correct API credentials, or adjust timeout settings

### 7.2 Runtime Issues

#### 7.2.1 High Memory Usage
- ▶️ Identify which container is using excess memory: `docker stats`
- ▶️ Common causes:
  - Embedding model loaded multiple times (check backend logs for duplicate loads)
  - Redis storing too much data (high key count or large values)
  - Qdrant holding excessive vectors (consider snapshot and restore with smaller dataset)
  - Memory leak in backend or worker processes
- ▶️ Solution: Restart affected service, adjust caching policies, or investigate memory leaks

#### 7.2.2 Slow Query Performance
- ▶️ Check admin dashboard for query latency metrics
- ▶️ Examine slow query log in PostgreSQL (if enabled)
- ▶️ Check Qdrant query latency and vector count
- ▶️ Verify embedding generation speed is normal
- ▶️ Solution: Re-index documents, optimize database queries, or scale resources

#### 7.2.3 Authentication Failures
- ▶️ Check backend logs for authentication errors
- ▶️ Verify JWT secret is consistent across all backend containers (if scaled)
- ▶️ Check system clock synchronization (JWT validation is time-sensitive)
- ▶️ Verify password hash in database matches expected value
- ▶️ Solution: Resync system clocks, reset admin password if needed, or verify JWT secret

#### 7.2.4 Document Processing Failures
- ▶️ Check worker logs for processing errors
- ▶️ Common causes:
  - Corrupted or unsupported file formats
  - OCR failure on scanned PDFs
  - Insufficient memory for large documents
  - Temporal workflow errors
- ▶️ Solution: Re-upload file in correct format, split large documents, or check Temporal service health

#### 7.2.5 Email Notification Failures
- ▶️ Check backend logs for email errors
- ▶️ Verify SMTP server accessibility from backend container
- ▶️ Test SMTP connection manually:
  ```bash
  docker-compose exec backend nc -vz smtp.example.com 587
  ```
- ▶️ Verify credentials and encryption settings
- ▶️ Solution: Fix SMTP settings, check firewall outbound rules, or verify email server status

### 7.3 Recovery Procedures

#### 7.3.1 Restarting a Single Service
- ▶️ Use: `docker-compose restart <service_name>`
- ▶️ Example: `docker-compose restart backend`
- ▶️ Monitor logs to confirm successful restart

#### 7.3.2 Restarting the Entire Stack
- ▶️ Use: `docker-compose restart`
- ▶️ This will restart all services in dependency order
- ▶️ Expect a brief downtime during restart

#### 7.3.3 Recreating Services from Scratch
- ▶️ Use: `docker-compose up -d --force-recreate`
- ▶️ This will recreate containers but preserve volumes (data)
- ▶️ Useful after configuration changes or image updates

#### 7.3.4 Complete Reset (Data Loss)
- ▶️ Warning: This will delete all data!
- ▶️ Use: `docker-compose down -v` followed by `docker-compose up -d`
- ▶️ The `-v` flag removes named volumes
- ▶️ Only use for fresh installations or when data loss is acceptable

#### 7.3.5 Restoring from Backup
- ▶️ Refer to Section 10.3 in the Administrator Guide for detailed restore procedures

---

## 8. Upgrading from Previous Versions

Since v1.0.0 is the first general availability release, there is no previous version to upgrade from. Future upgrades will follow this process:

### 8.1 Pre-Upgrade Checklist
- ▶️ Review release notes for breaking changes
- ▶️ Backup current installation (see Administrator Guide Section 10)
- ▶️ Read upgrade instructions specific to the target version
- ▶️ Schedule maintenance window and notify users
- ▶️ Prepare rollback plan

### 8.2 Upgrade Steps
1. ▶️ Pull new image versions: `docker-compose pull`
2. ▶️ Apply any new environment variables (check upgrade notes)
3. ▶️ Update docker-compose.yml if needed (review changes)
4. ▶️ Apply database migrations (if any): 
   - Usually runs automatically on container startup
   - Can be run manually: `docker-compose exec backend alembic upgrade head`
5. ▶️ Start updated stack: `docker-compose up -d`
6. ▶️ Verify functionality and monitor for issues
7. ▶️ Rollback if necessary using backup restore procedure

### 8.3 Post-Upgrade Verification
- ▶️ Perform smoke tests (Section 6.1)
- ▶️ Check admin dashboard for any warnings or errors
- ▶️ Verify that existing data and configurations are preserved
- ▶️ Monitor performance metrics for regressions

---

## 9. Uninstallation

To completely remove CampusAtlas from a server:

### 9.1 Stop and Remove Containers
```bash
cd /opt/campusatlas/infrastructure
docker-compose down -v  # The -v flag removes named volumes
```

### 9.2 Remove Images (Optional)
```bash
# Remove all images used by the stack
docker-compose images -q | xargs -r docker rmi
```

### 9.3 Remove Configuration and Data
```bash
# Remove the installation directory (contains configs, logs, backups)
sudo rm -rf /opt/campusatlas

# Remove any external mounts or persistent storage if used
# (Adjust paths according to your setup)
```

### 9.4 Remove System Users and Groups (Optional)
```bash
# Remove the docker group if created solely for this installation
# sudo groupdel docker

# Remove the installation user if created solely for this purpose
# sudo userdel -r campusatlas
```

### 9.5 Verify Removal
- ▶️ Confirm no CampusAtlas containers are running: `docker ps`
- ▶️ Confirm images are removed (if desired): `docker images | grep campusatlas`
- ▶️ Confirm installation directory is gone: `ls -ld /opt/campusatlas`

---

## 10. Appendix: Reference Configurations

### 10.1 Default docker-compose.prod.yml Services
The production Docker stack consists of these services:

| Service | Image | Purpose |
|---------|-------|---------|
| nginx | nginx:1.27-alpine | Reverse proxy and SSL termination |
| frontend | Built from ./frontend | Next.js application |
| backend | Built from ./backend | FastAPI API server |
| worker | Built from ./backend (Dockerfile.worker) | Temporal workflow worker |
| postgres | postgres:16-alpine | PostgreSQL database |
| redis | redis:7-alpine | Redis cache |
| qdrant | qdrant/qdrant:v1.10.0 | Vector database |
| temporal | temporalio/auto-setup:1.23.0 | Workflow engine |
| temporal-ui | temporalio/ui:2.2.0 | Temporal admin UI |

### 10.2 Example Environment Files
#### .env (infrastructure level)
```env
POSTGRES_PASSWORD=v1.strong.postgres.password.here
POSTGRES_USER=campusatlas
POSTGRES_DB=campusatlas
REDIS_PASSWORD=v1.strong.redis.password.here
TEMPORAL_PG_USER=campusatlas
TEMPORAL_PG_PASSWORD=v1.strong.temporal.postgres.password.here
```

#### backend.env (application level)
```env
DATABASE_URL=postgresql://campusatlas:v1.strong.postgres.password.here@postgres:5432/campusatlas
REDIS_URL=redis://:v1.strong.redis.password.here@redis:6379/0
QDRANT_URL=http://qdrant:6333
TEMPORAL_HOST=temporal:7233
TEMPORAL_TASK_QUEUE=ingestion-tasks
JWT_SECRET=64hexcharactersecretgeneratedwithopensslrandhex32
JWT_ALGORITHM=HS256
JWT_EXPIRY_MINUTES=60
ADMIN_USERNAME=admin
ADMIN_PASSWORD_HASH=$2y$05$EXAMPLEHASH....  # Generated with htpasswd -nbB admin password
CORS_ORIGINS=https://atlas.university.edu
GENERATION_MODEL=ollama/gemma3:4b
GENERATION_API_BASE=http://host.docker.internal:11434
GENERATION_TEMPERATURE=0.1
GENERATION_MAX_TOKENS=1000
GROUNDING_THRESHOLD=0.7
MAX_UPLOAD_SIZE=52428800
```

### 10.3 Example NGINX Configuration Snippets
The nginx.conf file in infrastructure/nginx/ includes these key sections:

#### SSL/TLS Configuration
```nginx
server {
    listen 443 ssl http2;
    server_name atlas.university.edu;

    ssl_certificate /etc/nginx/ssl/domain.crt;
    ssl_certificate_key /etc/nginx/ssl/domain.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_prefer_server_ciphers on;
    ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305:ECDHE-RSA-CHACHA20-POLY1305:DHE-RSA-AES128-GCM-SHA256:DHE-RSA-AES256-GCM-SHA384;

    # ... proxy configuration to frontend and backend ...
}
```

#### Rate Limiting
```nginx
# Define rate limiting zones
limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;
limit_req_zone $binary_remote_addr zone=login:10m rate=5r/m;

# Apply to API endpoints
location /api/ {
    limit_req zone=api burst=20 nodelay;
    # ... proxy pass ...
}
```

#### Security Headers
```nginx
add_header X-Content-Type-Options nosniff;
add_header X-Frame-Options SAMEORIGIN;
add_header X-XSS-Protection "1; mode=block";
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
add_header Referrer-Policy "strict-origin-when-cross-origin";
```

### 10.4 Example Systemd Service for Ollama (if used)
If running Ollama on the host for the generation model:

```ini
# /etc/systemd/system/ollama.service
[Unit]
Description=Ollama Service
After=network-online.target
Wants=network-online.target

[Service]
Type=exec
User=ollama
Group=ollama
ExecStart=/usr/local/bin/ollama serve
ExecStop=/usr/bin/pkill -f ollama
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl daemon-reload
sudo systemctl enable ollama.service
sudo systemctl start ollama.service
```

### 10.5 Example Backup Cron Job
To automate backups using the provided script:

```bash
# Edit crontab
crontab -e

# Add daily full backup at 2 AM
0 2 * * * /opt/campusatlas/scripts/backup.ps1 --type full >> /var/log/campusatlas/backup.log 2>&1

# Add incremental backup every 4 hours
0 */4 * * * /opt/campusatlas/scripts/backup.ps1 --type incremental >> /var/log/campusatlas/backup.log 2>&1
```

### 10.6 Example Monitoring Alert Rules (Prometheus)
Sample rules for alerting.yaml:

```yaml
groups:
- name: campusatlas.rules
  rules:
  - alert: CampusAtlasAPIDown
    expr: up{job="campusatlas-backend"} == 0
    for: 2m
    labels:
      severity: critical
    annotations:
      summary: "CampusAtlas API is down"
      description: "The CampusAtlas backend API has been down for more than 2 minutes."

  - alert: CampusAtlasHighLatency
    expr: histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket[5m])) by (le)) > 5
    for: 5m
    labels:
      severity: warning
    annotations:
      summary: "CampusAtlas API latency is high"
      description: "95th percentile API latency is above 5 seconds for more than 5 minutes."

  - alert: CampusAtlasLowCacheHitRate
    expr: 100 * (1 - (sum(rate(cache_hits_total[5m])) / sum(rate(cache_requests_total[5m]))) < 70
    for: 15m
    labels:
      severity: info
    annotations:
      summary: "CampusAtlas cache hit rate is low"
      description: "Cache hit rate has been below 70% for more than 15 minutes."
```

---

*This installation guide is provided as-is and may require adjustments based on your specific infrastructure and requirements.* 
*For the most current information, refer to the official documentation at: https://campusatlas.university.edu/docs/installation*
*© 2026 University Name. All rights reserved.*