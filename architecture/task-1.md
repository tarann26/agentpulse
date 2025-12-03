# Task 1: Project Setup & Environment

## System Overview

This task scaffolds the project directory structure, Docker infrastructure, and dependency manifest. It creates the foundational file tree that all other tasks build upon, including PostgreSQL and Redis containers via Docker Compose, and the application Dockerfile for containerized deployment.

## Files to Implement

### `requirements.txt`
- **Responsibilities:** Pin all Python dependencies for the project
- **Contents:**
  ```
  Flask==3.0.0
  SQLAlchemy==2.0.20
  psycopg2-binary==2.9.9
  redis==5.0.1
  pytest==7.4.3
  prometheus-client==0.18.0
  scikit-learn==1.3.2
  requests==2.31.0
  pyyaml==6.0.1
  python-dotenv==1.0.0
  ```

### `docker-compose.yml`
- **Responsibilities:** Define multi-container setup with PostgreSQL 15, Redis 7, and the agentpulse app service
- **Public Interface:**
  - Service `db`: PostgreSQL on port 5432, database `agentpulse`, user `agentpulse`, password from env
  - Service `redis`: Redis on port 6379
  - Service `app`: Flask app on port 5000, depends on db and redis
  - Named volumes for PostgreSQL data persistence
  - Shared network `agentpulse-net`
- **Dependencies:** None
- **Cross-Platform Notes:** Use standard Docker images that work on Linux, macOS, and Windows WSL. Avoid bind mounts with OS-specific paths for data volumes.

### `Dockerfile`
- **Responsibilities:** Multi-stage build for the Flask application
- **Public Interface:**
  - Base image: `python:3.11-slim`
  - Working directory: `/app`
  - Copies `requirements.txt` and installs dependencies
  - Copies application code
  - Exposes port 5000
  - Entry point: `python -m flask run --host=0.0.0.0`
- **Dependencies:** `requirements.txt`

### `.env.example`
- **Responsibilities:** Document all environment variables with sensible defaults
- **Public Interface:**
  ```
  FLASK_APP=app.main
  FLASK_ENV=development
  DATABASE_URL=postgresql://agentpulse:agentpulse@localhost:5432/agentpulse
  REDIS_URL=redis://localhost:6379/0
  LLM_API_KEY=
  LLM_API_URL=https://api.openai.com/v1
  ANOMALY_POLL_INTERVAL=60
  SLA_POLL_INTERVAL=60
  ```

### `agentpulse/app/__init__.py`
- **Responsibilities:** Empty init file marking `app` as a Python package
- **Dependencies:** None

### `agentpulse/app/api/__init__.py`
- **Responsibilities:** Empty init file marking `api` as a Python subpackage
- **Dependencies:** None

### `agentpulse/app/services/__init__.py`
- **Responsibilities:** Empty init file marking `services` as a Python subpackage
- **Dependencies:** None

### `agentpulse/app/models/__init__.py`
- **Responsibilities:** Empty init file marking `models` as a Python subpackage
- **Dependencies:** None

### `agentpulse/app/workers/__init__.py`
- **Responsibilities:** Empty init file marking `workers` as a Python subpackage
- **Dependencies:** None

### `agentpulse/tests/__init__.py`
- **Responsibilities:** Empty init file marking `tests` as a Python package
- **Dependencies:** None

### `agentpulse/migrations/` (directory)
- **Responsibilities:** Empty directory placeholder for SQL migration files
- **Dependencies:** None

### `agentpulse/docs/decisions/` (directory)
- **Responsibilities:** Empty directory placeholder for ADR markdown files
- **Dependencies:** None

## Dependency Contracts (Read-Only)

None. This is the root task with no upstream dependencies.
