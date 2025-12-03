# Task 8: Automated Test Case Generation Pipeline

## System Overview

This task implements the test generation pipeline that mines stored agent interaction traces to produce parameterized pytest test suites. It loads traces, extracts input/output pairs from spans, computes token embeddings via an LLM API client, clusters semantically similar interactions using cosine similarity, and emits Python test code as downloadable artifacts. The REST endpoint `POST /api/testgen/generate` triggers generation for specified traces.

## Files to Implement

### `app/api/testgen.py`
- **Responsibilities:** Flask blueprint defining the test generation endpoint. Accepts trace IDs, delegates to the pipeline, returns generated test code.
- **Public Interface:**
  ```python
  from flask import Blueprint

  testgen_bp = Blueprint("testgen", __name__, url_prefix="/api/testgen")

  @testgen_bp.route("/generate", methods=["POST"])
  def generate_tests() -> tuple[dict, int]:
      """
      POST /api/testgen/generate

      Request body:
      {
          "traceIds": ["trace-1", "trace-2", "trace-3"],
          "clusterThreshold": 0.85,
          "outputFormat": "pytest"
      }

      Query Parameters: None

      Response 200:
      {
          "testSuite": "import pytest\\n\\n@pytest.mark.parametrize(...)",
          "stats": {
              "tracesProcessed": 3,
              "interactionsExtracted": 45,
              "clustersFormed": 12,
              "testCasesGenerated": 12
          }
      }

      Response 400: {"error": "traceIds is required and must be a non-empty list"}
      Response 404: {"error": "No traces found for provided IDs"}
      """
      ...
  ```
- **Dependencies:**
  - `app.services.testgen_pipeline.TestGenPipeline` (this task)
  - `app.db` session (Task 3)

### `app/services/testgen_pipeline.py`
- **Responsibilities:** Full test generation pipeline: trace loading, interaction extraction, embedding computation, clustering, and pytest code generation.
- **Public Interface:**
  ```python
  from typing import Optional
  from sqlalchemy.orm import Session

  class TestGenPipeline:
      DEFAULT_CLUSTER_THRESHOLD: float = 0.85
      DEFAULT_OUTPUT_FORMAT: str = "pytest"

      def __init__(self, session: Session, llm_api_url: str, llm_api_key: str) -> None:
          """
          Initialize pipeline.

          Args:
              session: SQLAlchemy session for trace queries
              llm_api_url: Base URL for LLM embedding API
              llm_api_key: API key for LLM service
          """
          ...

      def generate(
          self,
          trace_ids: list[str],
          cluster_threshold: float = 0.85,
          output_format: str = "pytest",
      ) -> dict:
          """
          Run the full test generation pipeline.

          Steps:
          1. Load traces and spans from DB
          2. Extract input/output interaction pairs from span attributes
          3. Compute token embeddings for each interaction
          4. Cluster similar interactions using cosine similarity
          5. Generate parameterized pytest test code from cluster representatives

          Args:
              trace_ids: List of trace IDs to process
              cluster_threshold: Cosine similarity threshold for clustering (0-1)
              output_format: Output format ("pytest")

          Returns:
              {
                  "testSuite": str,  # Generated Python test code
                  "stats": {
                      "tracesProcessed": int,
                      "interactionsExtracted": int,
                      "clustersFormed": int,
                      "testCasesGenerated": int
                  }
              }

          Raises:
              ValueError: If trace_ids is empty or output_format unsupported
          """
          ...

      def _extract_interactions(self, spans: list) -> list[dict]:
          """
          Extract input/output pairs from span attributes.

          Looks for 'input' and 'output' keys in span attributes JSON.
          Returns list of:
          {
              "span_id": str,
              "operation_name": str,
              "input": str,
              "output": str,
              "service_name": str
          }
          """
          ...

      def _compute_embeddings(self, texts: list[str]) -> list[list[float]]:
          """
          Compute token embeddings via LLM API.

          Calls POST {llm_api_url}/embeddings with:
          {
              "input": texts,
              "model": "text-embedding-ada-002"
          }

          Returns list of embedding vectors.
          Falls back to TF-IDF vectors if API is unavailable.
          """
          ...

      def _cluster_interactions(
          self, interactions: list[dict], embeddings: list[list[float]], threshold: float
      ) -> list[list[dict]]:
          """
          Cluster interactions by cosine similarity.

          Uses sklearn.metrics.pairwise.cosine_similarity.
          Applies agglomerative-style clustering: interactions with similarity
          >= threshold are grouped together.

          Returns list of clusters, each cluster is a list of interaction dicts.
          """
          ...

      def _generate_pytest_code(self, clusters: list[list[dict]]) -> str:
          """
          Generate parameterized pytest test suite from clusters.

          For each cluster, selects a representative interaction and
          creates a @pytest.mark.parametrize test case.

          Returns complete Python source code string.
          """
          ...
  ```
- **Dependencies:**
  - `app.models.trace.Trace` (Task 2)
  - `app.models.trace.Span` (Task 2)
  - `sklearn.metrics.pairwise.cosine_similarity`
  - `requests` — for LLM API calls
  - `sqlalchemy.orm.Session`

## Dependency Contracts (Read-Only)

### From Task 2: `app/models/trace.py`
```python
class Trace(Base):
    __tablename__ = "traces"
    id: Mapped[str]
    service_name: Mapped[str]
    start_time: Mapped[datetime]
    end_time: Mapped[Optional[datetime]]
    status: Mapped[str]
    spans: Mapped[List["Span"]]

class Span(Base):
    __tablename__ = "spans"
    id: Mapped[str]
    trace_id: Mapped[str]
    parent_span_id: Mapped[Optional[str]]
    operation_name: Mapped[str]
    service_name: Mapped[str]
    start_time: Mapped[datetime]
    end_time: Mapped[datetime]
    duration_ms: Mapped[float]
    status: Mapped[str]
    attributes: Mapped[Optional[dict]]  # Contains "input" and "output" keys
```

### From Task 2: `app/config.py`
```python
class Config:
    LLM_API_KEY: str
    LLM_API_URL: str
```

### From Task 3: `app/__init__.py`
```python
db: SQLAlchemy
def create_app(config_class=None) -> Flask: ...
```

### From Task 3: Blueprint Registration
The `testgen_bp` blueprint is registered by `create_app()` in `app/__init__.py`.
