# Local Dev Environment Setup

Follow these steps to set up a local development environment.

## 1. Prerequisites
- Docker Compose (v2.20+)
- Python 3.11+
- Node.js 18+ (npm or yarn)

## 2. Step-by-Step Installation

### Step A: Clone the Repository & Configure Env
```bash
git clone https://github.com/itm-university/slm.git
cd slm
cp .env.example .env
```

### Step B: Launch Infrastructure Containers
```bash
docker compose up -d postgres redis qdrant temporal
```

### Step C: Install Backend Dependencies & Run Migrations
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: .\venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
```

### Step D: Seed Database
This populates the database and indexes mock course syllabus documents.
```bash
python scripts/seed_data.py
```

### Step E: Launch Frontend Client
```bash
cd ../frontend
npm install
npm run dev
```

The frontend will run at `http://localhost:3000`. You can execute test queries via the user interface.
