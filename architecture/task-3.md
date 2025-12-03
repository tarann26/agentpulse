# Task 3: Flask App Entry Point & Redis Cache Layer

## System Overview

This task bootstraps the Flask application factory, registers blueprints, initializes the database connection via SQLAlchemy, and sets up centralized error handlers. It also implements the Redis caching layer with typed get/set/invalidate helpers, which the metrics API uses for sub-10ms hot-path reads. This is the glue layer connecting configuration, models, and API routes.

## Files to Implement

### `app/__init__.py`
- **Responsibilities:** Application factory pattern. Creates and configures the Flask app, initializes SQLAlchemy with models, and registers all API blueprints.
- **Public Interface:**
  ```python
  from flask import Flask
  from sqlalchemy.orm import Session

  db: SQLAlchemy  # module-level SQLAlchemy instance

  def create_app(config_class: type | None = None) -> Flask:
      """
      Application factory.
      - Loads config from config_class (defaults to app.config.Config)
      - Initializes db (SQLAlchemy) with the app
      - Registers blueprints: traces_bp, metrics_bp, anomalies_bp, testgen_bp, slas_bp
      - Registers error handlers for 400, 404, 500
      - Returns configured Flask app
      """
      ...

  def get_db_session() -> Session:
      """Return the current scoped database session."""
      ...
  ```
- **Dependencies:**
  - `app.config.Config` (Task 2)
  - `app.models.trace.Base` (Task 2) — for `db.create_all()`
- **Example Usage:**
  ```python
  from app import create_app
  app = create_app()
  app.run()
  ```

### `app/main.py`
- **Responsibilities:** Entry point that invokes the application factory and runs the Flask development server. Importable as `flask run` target.
- **Public Interface:**
  ```python
  from app import create_app

  app = create_app()

  if __name__ == "__main__":
      app.run(host="0.0.0.0", port=5000, debug=True)
  ```
- **Dependencies:** `app.create_app` (this task)

### `app/cache.py`
- **Responsibilities:** Redis cache abstraction layer. Provides typed get/set/invalidate operations with TTL support and JSON serialization. Used by the metrics API for caching aggregated results.
- **Public Interface:**
  ```python
  import redis
  from typing import Any, Optional

  class CacheLayer:
      def __init__(self, redis_url: str) -> None:
          """Initialize Redis client from URL."""
          ...

      def get(self, key: str) -> Optional[dict]:
          """
          Retrieve cached value by key.
          Returns deserialized JSON dict or None if miss/expired.
          """
          ...

      def set(self, key: str, value: dict, ttl_seconds: int = 60) -> None:
          """
          Store value in cache with TTL.
          Value is JSON-serialized before storage.
          """
          ...

      def invalidate(self, key: str) -> None:
          """Delete a specific cache key."""
          ...

      def invalidate_pattern(self, pattern: str) -> None:
          """Delete all keys matching a glob pattern (e.g., 'metrics:*')."""
          ...

      def health_check(self) -> bool:
          """Return True if Redis is reachable, False otherwise."""
          ...

  cache: CacheLayer  # module-level singleton, initialized by create_app
  ```
- **Dependencies:** `redis` library, `app.config.Config.REDIS_URL`
- **Example Usage:**
  ```python
  from app.cache import cache

  # In metrics API handler:
  cached = cache.get("metrics:agent_service:1h")
  if cached:
      return cached
  result = compute_metrics(...)
  cache.set("metrics:agent_service:1h", result, ttl_seconds=60)
  ```

## Dependency Contracts (Read-Only)

### From Task 2: `app/config.py`
```python
class Config:
    SQLALCHEMY_DATABASE_URI: str
    SQLALCHEMY_TRACK_MODIFICATIONS: bool
    REDIS_URL: str
    TESTING: bool

class TestConfig(Config):
    TESTING: bool  # True
    SQLALCHEMY_DATABASE_URI: str  # sqlite:///:memory:
```

### From Task 2: `app/models/trace.py`
```python
class Base(DeclarativeBase):
    pass
```
Used by `create_app()` to call `Base.metadata.create_all(engine)`.
