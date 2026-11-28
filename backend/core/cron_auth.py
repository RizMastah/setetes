"""Authentication for the scheduled-jobs endpoint.

Two ways to call ``POST /api/v1/internal/run-jobs/``:

* **GitHub Actions OIDC (preferred, no shared secret).** The workflow asks
  GitHub for a short-lived ID token with audience ``CRON_OIDC_AUDIENCE`` and
  sends it as ``Authorization: Bearer <token>``. We verify GitHub's RS256
  signature against its published keys and require the token to come from
  ``CRON_OIDC_REPOSITORY`` on the ``main`` branch.
* **Shared secret.** ``X-Cron-Secret`` compared in constant time with
  ``CRON_SECRET`` (for other schedulers).
"""

import hmac
from functools import lru_cache

import jwt
from django.conf import settings

GITHUB_ISSUER = "https://token.actions.githubusercontent.com"
ALLOWED_REF = "refs/heads/main"


class CronAuthError(Exception):
    pass


@lru_cache(maxsize=1)
def _github_jwks() -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{GITHUB_ISSUER}/.well-known/jwks", cache_keys=True, lifespan=3600)


def verify_github_oidc(token: str, *, repository: str, audience: str, jwks=None) -> dict:
    """Return the token's claims if it is a valid GitHub Actions token for ``repository``."""
    client = jwks or _github_jwks()
    try:
        key = client.get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=audience,
            issuer=GITHUB_ISSUER,
            options={"require": ["exp", "iat", "iss", "aud", "repository", "ref"]},
        )
    except jwt.PyJWTError as exc:
        raise CronAuthError(f"invalid token: {exc}") from exc
    if claims.get("repository") != repository:
        raise CronAuthError("token is for another repository")
    if claims.get("ref") != ALLOWED_REF:
        raise CronAuthError("token is not from the main branch")
    return claims


def cron_enabled() -> bool:
    return bool(settings.CRON_SECRET or settings.CRON_OIDC_REPOSITORY)


def authenticate_cron(headers) -> str:
    """Raise ``CronAuthError`` unless the request carries valid cron credentials.

    Returns which method succeeded: ``"oidc"`` or ``"secret"``.
    """
    auth = headers.get("Authorization", "")
    if auth.startswith("Bearer ") and settings.CRON_OIDC_REPOSITORY:
        verify_github_oidc(
            auth.removeprefix("Bearer ").strip(),
            repository=settings.CRON_OIDC_REPOSITORY,
            audience=settings.CRON_OIDC_AUDIENCE,
        )
        return "oidc"
    given = headers.get("X-Cron-Secret", "")
    if settings.CRON_SECRET and given and hmac.compare_digest(given.encode(), settings.CRON_SECRET.encode()):
        return "secret"
    raise CronAuthError("missing or invalid credentials")
