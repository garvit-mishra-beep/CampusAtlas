# CampusAtlas V1 — Reverse Proxy Configuration

## Overview

CampusAtlas V1 uses **Nginx 1.27** as the reverse proxy/API gateway. It terminates TLS, routes traffic to the frontend and backend, enforces rate limiting, caches static assets, and applies security headers.

## Architecture

```
Client ──HTTPS──► Nginx (:443)
                    │
                    ├── / → Frontend (:3000) — Next.js SSR
                    │      ├── /_next/static → cached (7 days)
                    │      └── /static → cached (7 days)
                    │
                    └── /api/* → Backend (:8000) — FastAPI
                           ├── /api/auth/login → rate limited (5r/m)
                           ├── /api/query/stream → unbuffered SSE
                           ├── /api/admin/documents/upload → rate limited (10r/m)
                           └── /api/* → general (100r/s)
```

## Configuration File

**Location:** `infrastructure/nginx/nginx.conf`

### Key Features

#### 1. TLS Termination

```nginx
listen 443 ssl http2;
ssl_certificate     /etc/nginx/ssl/cert.pem;
ssl_certificate_key /etc/nginx/ssl/key.pem;
ssl_protocols TLSv1.2 TLSv1.3;
ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:...;
ssl_prefer_server_ciphers on;
ssl_session_cache shared:SSL:10m;
ssl_session_timeout 10m;
ssl_session_tickets off;
```

#### 2. HTTP → HTTPS Redirect

```nginx
server {
    listen 80 default_server;
    location /health { proxy_pass http://backend/health; }
    location / { return 301 https://$host$request_uri; }
}
```

The `/health` endpoint is accessible on HTTP for load balancer health checks.

#### 3. Rate Limiting Zones

| Zone | Rate | Burst | Applied To |
|------|------|-------|------------|
| `login` | 5 req/min | 3 | `/api/auth/login` |
| `api` | 100 req/s | 200 | All `/api/*` |
| `upload` | 10 req/min | 5 | `/api/admin/documents/upload` |
| `stream` | 20 req/s | 10 | `/api/query/stream` |

#### 4. Static Asset Caching

- `/_next/static` — cached for 7 days
- `/static` — cached for 7 days
- `/favicon.ico` — cached for 30 days
- Uses `proxy_cache` with a 1GB max cache size

#### 5. WebSocket / SSE Support

```nginx
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection "upgrade";
```

The streaming endpoint (`/api/query/stream`) has:
- **300s read timeout** (long-lived SSE)
- **Buffering disabled** (`proxy_buffering off`)
- **Cache disabled** (`proxy_cache off`)

#### 6. Security Headers

| Header | Value |
|--------|-------|
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains; preload` |
| `X-Content-Type-Options` | `nosniff` |
| `X-Frame-Options` | `DENY` |
| `X-XSS-Protection` | `0` |
| `Referrer-Policy` | `strict-origin-when-cross-origin` |
| `Permissions-Policy` | `camera=(), microphone=(), geolocation=(), interest-cohort=()` |
| `Content-Security-Policy` | `default-src 'self'; script-src 'self' 'unsafe-inline'; ...` |
| `X-Powered-By` | Hidden (proxy_hide_header) |
| `Server` | Hidden (proxy_hide_header) |

#### 7. Request Size Limits

- **General API:** 55 MB
- **Upload endpoint:** 55 MB (consistent with `MAX_UPLOAD_SIZE`)

## HTTPS Certificate Setup

### Option 1: Let's Encrypt (Production)

```bash
# Install certbot and get certificate
docker run --rm -p 80:80 \
  -v ./nginx/ssl:/etc/letsencrypt \
  certbot/certbot certonly --standalone \
  -d your-domain.com -d www.your-domain.com

# Copy certificates to nginx ssl directory
cp /etc/letsencrypt/live/your-domain.com/fullchain.pem ./nginx/ssl/cert.pem
cp /etc/letsencrypt/live/your-domain.com/privkey.pem ./nginx/ssl/key.pem

# Set up auto-renewal (cron job)
echo "0 3 * * * docker run --rm -p 80:80 -v $(pwd)/nginx/ssl:/etc/letsencrypt certbot/certbot renew" | crontab -
```

### Option 2: Self-Signed (Development/Internal)

```bash
mkdir -p nginx/ssl
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout nginx/ssl/key.pem \
  -out nginx/ssl/cert.pem \
  -subj "/CN=campusatlas.local"
```

### Option 3: Internal CA (Enterprise)

Use your organization's internal CA to issue a certificate for the service's DNS name.

## Customizing the Configuration

### Changing the Domain

Edit the `server_name` directive in `nginx.conf`:

```nginx
server_name your-domain.com;
```

### Adding Additional Rate Limit Rules

Add new `limit_req_zone` in the `http` block:

```nginx
limit_req_zone $binary_remote_addr zone=custom:10m rate=30r/m;
```

Then apply it in a `location` block:

```nginx
location /api/custom-endpoint {
    limit_req zone=custom burst=5 nodelay;
    proxy_pass http://backend;
}
```

### Modifying Caching Rules

Adjust cache durations and paths in the `location` blocks:

```nginx
location /_next/static {
    proxy_cache static;
    proxy_cache_valid 200 7d;  # Change duration here
    proxy_pass http://frontend;
}
```

### WebSocket Support

The configuration already handles WebSocket upgrades via:

```nginx
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection "upgrade";
```

No additional configuration is needed for WebSocket support.

## Testing the Configuration

### Validate Nginx config

```bash
docker exec campusatlas-nginx nginx -t
```

### Test rate limiting

```bash
# Should be allowed (first 3 requests)
for i in {1..3}; do
  curl -s -o /dev/null -w "%{http_code}\n" -X POST http://localhost/api/auth/login
done

# Should be rate limited (4th request)
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://localhost/api/auth/login
# Expected: 429
```

### Test security headers

```bash
curl -I https://localhost/
# Expected headers:
# Strict-Transport-Security: max-age=31536000
# X-Content-Type-Options: nosniff
# X-Frame-Options: DENY
```

### Test static caching

```bash
# First request
curl -s -o /dev/null -w "%{http_code} %{size_download}\n" https://localhost/_next/static/...

# Second request (should be cached)
curl -s -o /dev/null -w "%{http_code} %{size_download}\n" https://localhost/_next/static/...
# Expected X-Cache-Status: HIT
```

### Test streaming endpoint

```bash
curl -N -X POST https://localhost/api/query/stream \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"query":"What is the policy?","department":"CS"}'
# Expected: SSE events
```
