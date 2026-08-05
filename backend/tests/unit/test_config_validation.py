"""Production configuration validation (brief §6, rule #4)."""

from __future__ import annotations

from app.core.config import Environment, get_settings, production_config_problems


def _prod(**overrides):  # noqa: ANN003
    base = get_settings()
    return base.model_copy(update={"environment": Environment.PRODUCTION, **overrides})


def test_development_is_never_flagged() -> None:
    assert production_config_problems(get_settings()) == []


def test_insecure_production_is_flagged() -> None:
    problems = production_config_problems(_prod(debug=True))
    joined = " ".join(problems)
    assert "APP_DEBUG must be false" in joined
    assert "AUTH_SECRET" in joined  # test-secret is insecure
    assert any("database" in p for p in problems)  # default test creds


def test_clean_production_passes() -> None:
    base = get_settings()
    clean = base.model_copy(
        update={
            "environment": Environment.PRODUCTION,
            "debug": False,
            "log_json": True,
            "auth": base.auth.model_copy(update={"secret": "S" * 48}),
            "storage": base.storage.model_copy(
                update={
                    "access_key": "prod-access",
                    "secret_key": "prod-secret-value",
                    "secure": True,
                }
            ),
            "database": base.database.model_copy(
                update={"url": "postgresql+asyncpg://prod:strong-pass@db:5432/campusatlas"}
            ),
            "security": base.security.model_copy(
                update={"cors_allow_origins": "https://app.example.edu"}
            ),
        }
    )
    assert production_config_problems(clean) == []


def test_wildcard_cors_is_rejected_in_production() -> None:
    base = get_settings()
    prod = base.model_copy(
        update={
            "environment": Environment.PRODUCTION,
            "security": base.security.model_copy(update={"cors_allow_origins": "*"}),
        }
    )
    assert any("wildcard CORS" in p for p in production_config_problems(prod))
