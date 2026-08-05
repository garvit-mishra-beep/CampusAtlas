"""Application configuration.

Twelve-Factor App (III. Config): every value comes from the environment; nothing
operational is hardcoded. Env var names for retrieval/model tuning follow
docs/03_ARCHITECTURE.md §6 verbatim so the code and the documentation cannot
drift apart.

Settings are grouped by concern (database, redis, storage, auth, models,
retrieval) using nested Pydantic models. The retrieval/model fields exist as
*configuration only* in Phase 1 — no code reads them to do retrieval yet.
"""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(StrEnum):
    """Deployment environment — drives logging format and safety defaults."""

    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


_CONFIG = SettingsConfigDict(
    env_file=".env",
    env_file_encoding="utf-8",
    extra="ignore",
    case_sensitive=False,
)


class DatabaseSettings(BaseSettings):
    """PostgreSQL 16 + pgvector — docs/ADR-001, docs/04_DATABASE.md."""

    model_config = _CONFIG

    # Async SQLAlchemy DSN (asyncpg driver). Required — no default DSN so a
    # misconfigured environment fails loudly instead of silently using a
    # throwaway database.
    url: str = Field(alias="DATABASE_URL")
    pool_size: int = Field(default=5, alias="DB_POOL_SIZE")
    max_overflow: int = Field(default=10, alias="DB_MAX_OVERFLOW")
    pool_timeout: int = Field(default=30, alias="DB_POOL_TIMEOUT")
    echo: bool = Field(default=False, alias="DB_ECHO")


class RedisSettings(BaseSettings):
    """Redis 7 — ARQ job queue backing store + cache — docs/03 §3."""

    model_config = _CONFIG

    url: str = Field(alias="REDIS_URL")


class StorageSettings(BaseSettings):
    """S3-compatible object storage (MinIO self-hosted) — docs/02 §4."""

    model_config = _CONFIG

    provider: str = Field(default="minio", alias="STORAGE_PROVIDER")
    endpoint: str = Field(alias="MINIO_ENDPOINT")
    access_key: str = Field(alias="MINIO_ACCESS_KEY")
    secret_key: str = Field(alias="MINIO_SECRET_KEY")
    bucket: str = Field(default="campusatlas-documents", alias="MINIO_BUCKET")
    secure: bool = Field(default=False, alias="MINIO_SECURE")
    region: str = Field(default="us-east-1", alias="MINIO_REGION")
    # Upload validation bounds (Phase 3A brief §3). 1 KiB floor is well below
    # any legitimate PDF/DOCX/PPTX and catches near-empty/garbage uploads; 100
    # MiB ceiling is a starting value, tunable without a code change.
    min_upload_size_bytes: int = Field(default=1_024, alias="MIN_UPLOAD_SIZE_BYTES")
    max_upload_size_bytes: int = Field(default=104_857_600, alias="MAX_UPLOAD_SIZE_BYTES")


class AuthSettings(BaseSettings):
    """Auth.js-compatible session secret — docs/02 §7."""

    model_config = _CONFIG

    secret: str = Field(alias="AUTH_SECRET")
    session_ttl_seconds: int = Field(default=86_400, alias="AUTH_SESSION_TTL_SECONDS")


class ModelSettings(BaseSettings):
    """Embedding / reranker / generation model identifiers — docs/03 §6, ADR-003.

    Configuration only in Phase 1. `generation_model` is intentionally an open
    decision (docs/02 §11) and may be empty.
    """

    model_config = _CONFIG

    # NOTE: embedding_model / embedding_dim moved to EmbeddingSettings in Phase 4
    # so the embedding pipeline's knobs have exactly one owner.
    reranker_model: str = Field(default="BAAI/bge-reranker-v2-m3", alias="RERANKER_MODEL")
    generation_model: str = Field(default="", alias="GENERATION_MODEL")


class EmbeddingSettings(BaseSettings):
    """Semantic indexing knobs (Phase 4 brief §17). See ADR-003 + ADR-006.

    The model is an implementation detail; the index is the product. Every knob
    here is environment-driven so a model upgrade is a config change plus a
    re-index, never a code change (ADR-006, Upgrade strategy).
    """

    model_config = _CONFIG

    provider: str = Field(default="bge-m3", alias="EMBEDDING_PROVIDER")
    model: str = Field(default="BAAI/bge-m3", alias="EMBEDDING_MODEL")
    # Bumped whenever the embedding *contract* changes (input construction,
    # pooling, normalization) without the model name changing. Part of the
    # staleness key, so bumping it re-indexes the corpus.
    version: str = Field(default="1", alias="EMBEDDING_VERSION")

    dense_dim: int = Field(default=1024, alias="EMBEDDING_DIM")
    # XLM-RoBERTa vocabulary size — BGE-M3's sparse output space (ADR-006).
    sparse_dim: int = Field(default=250_002, alias="EMBEDDING_SPARSE_DIM")
    # pgvector's HNSW index rejects sparsevec values with >1000 non-zeros, so
    # sparse terms are pruned by weight. A hard index constraint, not a choice.
    max_sparse_terms: int = Field(default=1_000, alias="EMBEDDING_MAX_SPARSE_TERMS")

    batch_size: int = Field(default=16, alias="EMBEDDING_BATCH_SIZE")
    max_seq_length: int = Field(default=8_192, alias="EMBEDDING_MAX_SEQ_LENGTH")
    normalize: bool = Field(default=True, alias="EMBEDDING_NORMALIZE")
    device: str = Field(default="cpu", alias="EMBEDDING_DEVICE")  # cpu | cuda
    use_fp16: bool = Field(default=False, alias="EMBEDDING_USE_FP16")
    threads: int = Field(default=0, alias="EMBEDDING_THREADS")  # 0 = torch default
    # ARQ retries for transient indexing failures.
    max_retries: int = Field(default=2, alias="EMBEDDING_MAX_RETRIES")


class RetrievalSettings(BaseSettings):
    """Retrieval funnel tuning knobs — docs/03 §6, docs/05 §3.2.

    Registered here (config only) so Phase 2 retrieval code reads tunables from
    the environment rather than magic numbers. No retrieval logic exists yet.
    """

    model_config = _CONFIG

    # Per-leg candidate pool (docs/05 §3.2: dense top 100, sparse top 100).
    dense_top_k: int = Field(default=100, alias="DENSE_TOP_K")
    sparse_top_k: int = Field(default=100, alias="SPARSE_TOP_K")
    rrf_k: int = Field(default=60, alias="RRF_K")
    # Fused candidate-set size handed to Phase 6 reranking (docs/05 §3.2 top 30).
    rerank_top_n: int = Field(default=30, alias="RERANK_TOP_N")
    final_top_k: int = Field(default=5, alias="FINAL_TOP_K")

    # --- Phase 5 hybrid-retrieval knobs (brief §15) ---
    # Minimum cosine similarity a dense hit must clear (0.0 = keep all).
    similarity_threshold: float = Field(default=0.0, alias="RETRIEVAL_SIMILARITY_THRESHOLD")
    # Per-leg timeout; a slow/failed leg degrades to the other (brief §20).
    leg_timeout_ms: int = Field(default=100, alias="RETRIEVAL_LEG_TIMEOUT_MS")
    # Soft end-to-end budget, surfaced in metrics when exceeded (docs/05 §7).
    max_retrieval_latency_ms: int = Field(default=150, alias="MAX_RETRIEVAL_LATENCY_MS")

    # Caching (brief §16). Governance is NEVER cached: cached candidates are
    # re-validated against live document state on every hit.
    cache_enabled: bool = Field(default=False, alias="RETRIEVAL_CACHE_ENABLED")
    cache_l1_size: int = Field(default=512, alias="RETRIEVAL_CACHE_L1_SIZE")
    cache_l1_ttl_seconds: int = Field(default=60, alias="RETRIEVAL_CACHE_L1_TTL_SECONDS")
    cache_l2_ttl_seconds: int = Field(default=300, alias="RETRIEVAL_CACHE_L2_TTL_SECONDS")

    # NOTE: CHUNK_MAX_TOKENS moved to ChunkingSettings in Phase 3C so it has
    # exactly one owner (it is a chunking knob, not a retrieval knob).


class RerankingSettings(BaseSettings):
    """Cross-encoder reranking knobs (Phase 6 brief §16). See ADR-008.

    Reranking runs at *query* time in the API process (like Phase 5 query
    embedding), so every knob is environment-driven — a model swap or a budget
    change is a config change, never a code change. The model id itself lives in
    `ModelSettings.reranker_model` (docs/03 §6) and is not duplicated here.

    `enabled=False` by default: the reranker requires the `[embedding]` extra
    (FlagEmbedding). When disabled — or if the model is unavailable, times out,
    or fails — the engine returns the validated Hybrid Retrieval ordering
    unchanged (brief rule #6). Turning it on never changes *which* candidates are
    eligible, only their order.
    """

    model_config = _CONFIG

    enabled: bool = Field(default=False, alias="RERANKING_ENABLED")
    # Input funnel: rerank the fused top-N (docs/05 §3.2 → 30); narrow to top_k
    # (docs/05 §3.2 → 5). Defaults mirror RetrievalSettings so the funnel is one
    # shape; overridable per request.
    max_candidates: int = Field(default=30, alias="RERANKING_MAX_CANDIDATES")
    top_k: int = Field(default=5, alias="RERANKING_TOP_K")

    # Batch inference (brief §4).
    batch_size: int = Field(default=16, alias="RERANKING_BATCH_SIZE")
    timeout_ms: int = Field(default=180, alias="RERANKING_TIMEOUT_MS")
    max_retries: int = Field(default=1, alias="RERANKING_MAX_RETRIES")
    # Soft end-to-end budget, surfaced in metrics when exceeded. docs/05 §7
    # budgets reranking at 180ms; brief §20's 120ms is tracked as aspirational.
    max_latency_budget_ms: int = Field(default=180, alias="RERANKING_MAX_LATENCY_BUDGET_MS")

    # Score calibration (brief §5). Raw logits are sigmoid-normalized to [0,1];
    # a candidate below `min_confidence` after calibration is dropped (docs/05
    # §3.5: "if reranking returns nothing above a minimum relevance threshold").
    min_confidence: float = Field(default=0.0, alias="RERANKING_MIN_CONFIDENCE")

    # Duplicate suppression (brief §6) + diversity (brief §7). Off by default:
    # both are recall-neutral only when conservatively tuned, so they are opt-in.
    duplicate_suppression_enabled: bool = Field(default=True, alias="RERANKING_DEDUP_ENABLED")
    diversity_enabled: bool = Field(default=False, alias="RERANKING_DIVERSITY_ENABLED")
    # MMR trade-off: 1.0 = pure relevance, 0.0 = pure diversity. Relevance-
    # dominant by default so diversity can never sacrifice relevance (brief §7).
    diversity_lambda: float = Field(default=0.7, alias="RERANKING_DIVERSITY_LAMBDA")

    # Model runtime (mirrors EmbeddingSettings; the reranker is CPU by default).
    device: str = Field(default="cpu", alias="RERANKING_DEVICE")  # cpu | cuda
    use_fp16: bool = Field(default=False, alias="RERANKING_USE_FP16")
    max_seq_length: int = Field(default=512, alias="RERANKING_MAX_SEQ_LENGTH")
    # Load + warm the model on first construction so the first real query does
    # not pay the cold-start cost (brief §2, §17).
    warmup: bool = Field(default=True, alias="RERANKING_WARMUP")


class ContextSettings(BaseSettings):
    """Context Assembly knobs (Phase 7 brief §20). See ADR-009.

    Assembly turns the reranked evidence into the evidence *package* the future
    LLM (Phase 8) will consume. Every knob is environment-driven. Nothing here
    touches an LLM — assembly is pure transformation of already-governed evidence.
    """

    model_config = _CONFIG

    # Token budget (brief §9). Presets 2/4/8/16/32K are just values of this knob.
    max_tokens: int = Field(default=8_000, alias="CONTEXT_MAX_TOKENS")

    # Parent–child expansion (brief §3). Off-by-count means "don't expand".
    expansion_enabled: bool = Field(default=True, alias="CONTEXT_EXPANSION_ENABLED")
    expansion_depth: int = Field(default=1, alias="CONTEXT_EXPANSION_DEPTH")
    # Max parent/child blocks added per retrieved block. Children default 0: a
    # broad section can explode context, so downward expansion is opt-in.
    max_parent_expansion: int = Field(default=2, alias="CONTEXT_MAX_PARENT_EXPANSION")
    max_child_expansion: int = Field(default=0, alias="CONTEXT_MAX_CHILD_EXPANSION")

    # Deduplication + lossless compression (brief §7, §8).
    dedup_enabled: bool = Field(default=True, alias="CONTEXT_DEDUP_ENABLED")
    compression_enabled: bool = Field(default=True, alias="CONTEXT_COMPRESSION_ENABLED")
    # Merge consecutive same-version chunks (verbatim concat, citations unioned).
    # Off by default — conservative (brief §8, ADR-009).
    merge_adjacent: bool = Field(default=False, alias="CONTEXT_MERGE_ADJACENT")

    # Structural caps (brief §20): ceilings on reconstructed tables/lists.
    max_tables: int = Field(default=20, alias="CONTEXT_MAX_TABLES")
    max_lists: int = Field(default=20, alias="CONTEXT_MAX_LISTS")

    # Ordering strategy (brief §10, §20): "rerank" (by cross-encoder rank) or
    # "document" (by document then section order).
    ordering_strategy: str = Field(default="rerank", alias="CONTEXT_ORDERING_STRATEGY")

    # Soft latency budget, surfaced in metrics when exceeded (brief §21).
    max_latency_budget_ms: int = Field(default=80, alias="CONTEXT_MAX_LATENCY_BUDGET_MS")


class GenerationSettings(BaseSettings):
    """Grounded Generation knobs (Phase 8 brief §18). See ADR-010.

    The FIRST LLM in the system. Off by default: generation requires the
    `[generation]` extra (httpx) and a configured provider/model. Every knob is
    environment-driven, and defaults prioritise determinism (temperature 0). The
    model id lives in `ModelSettings.generation_model` (docs/03 §6); it is not
    duplicated here. `api_key` is a secret — read from the environment, never
    logged.
    """

    model_config = _CONFIG

    enabled: bool = Field(default=False, alias="GENERATION_ENABLED")
    provider: str = Field(default="openai", alias="GENERATION_PROVIDER")
    # OpenAI-compatible base URL: OpenAI, Ollama (/v1), vLLM, OpenRouter all fit.
    base_url: str = Field(default="", alias="GENERATION_BASE_URL")
    api_key: str = Field(default="", alias="GENERATION_API_KEY")

    # Determinism first (brief §18): temperature 0, top_p 1.
    temperature: float = Field(default=0.0, alias="GENERATION_TEMPERATURE")
    top_p: float = Field(default=1.0, alias="GENERATION_TOP_P")
    max_output_tokens: int = Field(default=1_024, alias="GENERATION_MAX_OUTPUT_TOKENS")

    streaming_enabled: bool = Field(default=True, alias="GENERATION_STREAMING_ENABLED")
    timeout_ms: int = Field(default=30_000, alias="GENERATION_TIMEOUT_MS")
    # Retry generation once on a failed validation (brief §11).
    max_retries: int = Field(default=1, alias="GENERATION_MAX_RETRIES")

    # Minimum sentence lexical-overlap to count as grounded (brief §10).
    grounding_threshold: float = Field(default=0.5, alias="GENERATION_GROUNDING_THRESHOLD")
    # Default response language: en | hi | hinglish (brief §7).
    default_language: str = Field(default="en", alias="GENERATION_DEFAULT_LANGUAGE")


class EvaluationSettings(BaseSettings):
    """Evaluation-platform knobs (Phase 9 brief §18, §22). See ADR-011.

    The platform measures the whole pipeline; it adds no AI capability. Runs are
    reproducible and versioned. Every knob is environment-driven.
    """

    model_config = _CONFIG

    # Bounded concurrency for a run (brief §22 — parallel execution).
    concurrency: int = Field(default=8, alias="EVAL_CONCURRENCY")
    # Default synthetic golden-dataset size when none is supplied.
    default_dataset_size: int = Field(default=200, alias="EVAL_DEFAULT_DATASET_SIZE")
    # Regression tolerances (brief §15): a metric may drop by at most this fraction
    # before it is a regression; latency may rise by at most this fraction.
    regression_tolerance: float = Field(default=0.01, alias="EVAL_REGRESSION_TOLERANCE")
    latency_regression_tolerance: float = Field(
        default=0.10, alias="EVAL_LATENCY_REGRESSION_TOLERANCE"
    )
    # Non-negotiable gate targets (brief §24, rules #5–#7).
    min_governance_accuracy: float = Field(default=1.0, alias="EVAL_MIN_GOVERNANCE_ACCURACY")
    max_hallucination_rate: float = Field(default=0.0, alias="EVAL_MAX_HALLUCINATION_RATE")
    min_citation_accuracy: float = Field(default=1.0, alias="EVAL_MIN_CITATION_ACCURACY")


class ObservabilitySettings(BaseSettings):
    """Observability knobs (Phase 10 brief §13). See ADR-012.

    Observability adds no AI capability and stays low-overhead (brief §15): all
    collection is in-memory and O(1). Every value is environment-driven.
    """

    model_config = _CONFIG

    enabled: bool = Field(default=True, alias="OBSERVABILITY_ENABLED")
    # Fraction of requests to record full traces for (1.0 = all; low overhead).
    trace_sampling: float = Field(default=1.0, alias="OBS_TRACE_SAMPLING")
    # Ring-buffer sizes for recent traces / slow samples (bounded memory).
    max_traces: int = Field(default=256, alias="OBS_MAX_TRACES")
    max_slow_samples: int = Field(default=128, alias="OBS_MAX_SLOW_SAMPLES")
    histogram_window: int = Field(default=1_024, alias="OBS_HISTOGRAM_WINDOW")

    # Alert thresholds (brief §6).
    latency_p95_alert_ms: float = Field(default=3_000.0, alias="OBS_LATENCY_P95_ALERT_MS")
    error_rate_alert: float = Field(default=0.05, alias="OBS_ERROR_RATE_ALERT")
    queue_backlog_alert: int = Field(default=100, alias="OBS_QUEUE_BACKLOG_ALERT")

    # Cost monitoring (brief §7): USD per 1K tokens.
    prompt_token_cost_per_1k: float = Field(default=0.0, alias="OBS_PROMPT_TOKEN_COST_PER_1K")
    completion_token_cost_per_1k: float = Field(
        default=0.0, alias="OBS_COMPLETION_TOKEN_COST_PER_1K"
    )
    embedding_token_cost_per_1k: float = Field(default=0.0, alias="OBS_EMBEDDING_TOKEN_COST_PER_1K")
    # Monitor the (optional) LLM provider in readiness (brief §5).
    monitor_llm_provider: bool = Field(default=False, alias="OBS_MONITOR_LLM_PROVIDER")


class SecuritySettings(BaseSettings):
    """Production security hardening (Phase 11 brief §10, §12). See ADR-013.

    Secure by default: strict headers, deny-by-default CORS, request-size limits,
    and rate limits — all environment-driven. Production startup fails on insecure
    configuration (`production_config_problems`, rule #4).
    """

    model_config = _CONFIG

    # Security headers (brief §10).
    hsts_enabled: bool = Field(default=True, alias="SECURITY_HSTS_ENABLED")
    hsts_max_age: int = Field(default=63_072_000, alias="SECURITY_HSTS_MAX_AGE")  # 2 years
    content_security_policy: str = Field(
        default="default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        alias="SECURITY_CSP",
    )
    frame_options: str = Field(default="DENY", alias="SECURITY_FRAME_OPTIONS")
    referrer_policy: str = Field(default="no-referrer", alias="SECURITY_REFERRER_POLICY")
    permissions_policy: str = Field(
        default="geolocation=(), microphone=(), camera=()", alias="SECURITY_PERMISSIONS_POLICY"
    )

    # CORS (brief §21 — no unsafe CORS). Deny-by-default: empty = no cross-origin.
    cors_allow_origins: str = Field(default="", alias="SECURITY_CORS_ORIGINS")
    cors_allow_credentials: bool = Field(default=False, alias="SECURITY_CORS_CREDENTIALS")

    # Request body size ceiling (brief §10). Generous enough for uploads, blocks
    # absurd bodies early via Content-Length (413).
    max_request_body_bytes: int = Field(
        default=134_217_728, alias="SECURITY_MAX_REQUEST_BODY_BYTES"  # 128 MiB
    )

    # Rate limiting (brief §12), requests per window per client.
    rate_limit_enabled: bool = Field(default=True, alias="RATE_LIMIT_ENABLED")
    rate_limit_window_seconds: int = Field(default=60, alias="RATE_LIMIT_WINDOW_SECONDS")
    rate_limit_default: int = Field(default=120, alias="RATE_LIMIT_DEFAULT")
    rate_limit_generation: int = Field(default=30, alias="RATE_LIMIT_GENERATION")
    rate_limit_upload: int = Field(default=20, alias="RATE_LIMIT_UPLOAD")
    rate_limit_evaluation: int = Field(default=5, alias="RATE_LIMIT_EVALUATION")
    rate_limit_admin: int = Field(default=60, alias="RATE_LIMIT_ADMIN")

    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_allow_origins.split(",") if o.strip()]


class ChunkingSettings(BaseSettings):
    """Structural chunking knobs (Phase 3C brief §8).

    Structure is the primary boundary; these are secondary. `CHUNK_MAX_TOKENS`
    keeps its documented name (docs/03 §6) and role — "a ceiling for the rare
    oversized clause, not the primary splitting mechanism" (docs/05 §2.2) — but
    its default moves 512 → 1000 per brief §8. docs/05 §3.2 explicitly calls
    these numbers starting values, tunable without a code change.
    """

    model_config = _CONFIG

    target_min_tokens: int = Field(default=400, alias="CHUNK_TARGET_MIN_TOKENS")
    target_max_tokens: int = Field(default=800, alias="CHUNK_TARGET_MAX_TOKENS")
    max_tokens: int = Field(default=1_000, alias="CHUNK_MAX_TOKENS")
    # Chunks shorter than this are flagged as too small (headings/tables exempt).
    min_chunk_chars: int = Field(default=32, alias="CHUNK_MIN_CHARS")
    # Repeat a unit's lead-in sentence at the top of its continuation chunks.
    intro_overlap: bool = Field(default=True, alias="CHUNK_INTRO_OVERLAP")


class IngestionSettings(BaseSettings):
    """Document-intelligence pipeline knobs (Phase 3B). All tunable via env,
    nothing hardcoded (docs/03 §6)."""

    model_config = _CONFIG

    # Which parser adapter to use. Only "docling" is implemented, but the name
    # is config so a replacement adapter is a one-line change (brief §1).
    parser_backend: str = Field(default="docling", alias="PARSER_BACKEND")
    # OCR policy: off | auto | force. `auto` = OCR only pages lacking a text
    # layer (brief §11 — only when necessary).
    ocr_mode: str = Field(default="auto", alias="OCR_MODE")
    ocr_languages: str = Field(default="en", alias="OCR_LANGUAGES")  # comma-separated
    # Below this many characters of body text a parse is treated as unusable.
    min_text_chars: int = Field(default=32, alias="MIN_TEXT_CHARS")
    # Hard ceiling on a single parse (brief §16 timeouts).
    parse_timeout_seconds: int = Field(default=180, alias="PARSE_TIMEOUT_SECONDS")
    # ARQ retries for transient failures only (brief §20).
    max_parse_retries: int = Field(default=2, alias="MAX_PARSE_RETRIES")


class Settings(BaseSettings):
    """Root application settings — the single object injected everywhere.

    Sub-settings are constructed from the same process environment, so each
    group can also be used standalone (e.g. in a worker that only needs Redis).
    """

    model_config = _CONFIG

    # --- Application / environment ---
    app_name: str = Field(default="CampusAtlas", alias="APP_NAME")
    environment: Environment = Field(default=Environment.DEVELOPMENT, alias="APP_ENV")
    debug: bool = Field(default=False, alias="APP_DEBUG")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    log_json: bool = Field(default=True, alias="LOG_JSON")
    api_v1_prefix: str = Field(default="/api/v1", alias="API_V1_PREFIX")
    request_timeout_ms: int = Field(default=10_000, alias="REQUEST_TIMEOUT_MS")

    # --- Grouped sub-settings ---
    # Each sub-settings model reads its own fields from the environment, so the
    # default_factory constructs them with no explicit args.
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    storage: StorageSettings = Field(default_factory=StorageSettings)
    auth: AuthSettings = Field(default_factory=AuthSettings)
    models: ModelSettings = Field(default_factory=ModelSettings)
    retrieval: RetrievalSettings = Field(default_factory=RetrievalSettings)
    reranking: RerankingSettings = Field(default_factory=RerankingSettings)
    context: ContextSettings = Field(default_factory=ContextSettings)
    generation: GenerationSettings = Field(default_factory=GenerationSettings)
    evaluation: EvaluationSettings = Field(default_factory=EvaluationSettings)
    observability: ObservabilitySettings = Field(default_factory=ObservabilitySettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    ingestion: IngestionSettings = Field(default_factory=IngestionSettings)
    chunking: ChunkingSettings = Field(default_factory=ChunkingSettings)
    embedding: EmbeddingSettings = Field(default_factory=EmbeddingSettings)

    @property
    def is_production(self) -> bool:
        return self.environment is Environment.PRODUCTION


_INSECURE_SECRETS = frozenset(
    {"", "test", "test-secret", "ci", "ci-secret", "change-me", "changeme", "secret", "minioadmin"}
)


def production_config_problems(settings: Settings) -> list[str]:
    """Validate production configuration (brief §6, rule #4). Returns a list of
    problems; an empty list means the configuration is production-safe. Only
    enforced when the environment is production — dev/test/staging are exempt."""
    if not settings.is_production:
        return []
    problems: list[str] = []
    if settings.debug:
        problems.append("APP_DEBUG must be false in production")
    if not settings.log_json:
        problems.append("LOG_JSON must be true in production")
    if settings.auth.secret in _INSECURE_SECRETS or len(settings.auth.secret) < 32:
        problems.append("AUTH_SECRET must be a strong (>= 32 char) non-default value")
    if "*" in settings.security.cors_allow_origins:
        problems.append("wildcard CORS origin is not permitted in production")
    if settings.security.cors_allow_credentials and not settings.security.cors_origins():
        problems.append("CORS credentials enabled without an explicit origin allowlist")
    if settings.storage.access_key in _INSECURE_SECRETS or (
        settings.storage.secret_key in _INSECURE_SECRETS
    ):
        problems.append("MINIO credentials must not be default/empty in production")
    if not settings.storage.secure:
        problems.append("MINIO_SECURE must be true in production")
    if "campusatlas:campusatlas@" in settings.database.url or "test:test@" in settings.database.url:
        problems.append("default database credentials must not be used in production")
    return problems


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings singleton.

    Cached so configuration is parsed once. Used as a FastAPI dependency
    (see app.core.dependencies) to keep handlers free of global imports.
    """

    return Settings()
