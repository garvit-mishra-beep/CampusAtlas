# Local Development Setup Guide

This guide describes how to run and configure the local development environment for **CampusAtlas**.

---

## 1. Prerequisites

Before setting up, make sure your computer has the following tools installed:
- **Docker Desktop** (with Compose v2.20+)
- **Python** (version 3.11 or 3.12)
- **Node.js** (version 18.0 or higher)
- **Git**

---

## 2. Step-by-Step Installation

### Step A: Clone the Repository and Environment Setup
```bash
git clone https://github.com/garvit-mishra-beep/CampusAtlas.git
cd CampusAtlas
cp .env.example .env
```

### Step B: Launch Containers
Run the Docker Compose suite in the background:
```bash
docker compose up -d
```
Verify that the services are online by running `docker compose ps`.

### Step C: Backend Environment Setup
1. Change into the backend folder:
   ```bash
   cd backend
   ```
2. Create and activate a Python virtual environment:
   ```bash
   python -m venv .venv
   source .venv/Scripts/activate  # On Windows: .venv\Scripts\activate
   ```
3. Install the package in development mode:
   ```bash
   pip install -e ".[dev]"
   ```
4. Run Alembic database migrations:
   ```bash
   alembic upgrade head
   ```

### Step D: Frontend Environment Setup
1. Change into the frontend folder:
   ```bash
   cd ../frontend
   ```
2. Install npm packages:
   ```bash
   npm install
   ```
3. Run the development server:
   ```bash
   npm run dev
   ```

---

## 3. Environment Variables Configuration

The `.env` file at the root manages configuration for both containers and local scripts.

| Key | Description | Default |
| :--- | :--- | :--- |
| `DATABASE_URL` | PostgreSQL connection string | `postgresql+asyncpg://postgres:postgres@localhost:5432/campusatlas` |
| `REDIS_URL` | Redis server address | `redis://localhost:6379/0` |
| `MINIO_ENDPOINT` | MinIO server address | `localhost:9000` |
| `MINIO_ACCESS_KEY` | MinIO access key credential | `minioadmin` |
| `MINIO_SECRET_KEY` | MinIO secret key credential | `minioadmin` |
