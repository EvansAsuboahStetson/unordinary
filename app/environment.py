"""Deployment policy shared by the local web service and media worker."""
import os
import re
from urllib.parse import urlsplit


def video_uploads_enabled() -> bool:
    managed = os.getenv("UNORDINARY_AUTH_PROVIDER") == "descope"
    value = os.getenv("UNORDINARY_VIDEO_UPLOADS", "0" if managed else "1")
    if value not in {"0", "1"}:
        raise RuntimeError("UNORDINARY_VIDEO_UPLOADS must be 0 or 1.")
    if managed and value == "1":
        raise RuntimeError("Managed identity rehearsal requires video uploads to be disabled.")
    return value == "1"


def require_development_environment() -> None:
    environment = os.getenv("UNORDINARY_ENV", "development")
    if environment in {"staging", "production"}:
        raise RuntimeError(
            "This release supports local development only. "
            "Hosted staging and production startup are disabled."
        )
    if environment != "development":
        raise RuntimeError(
            "Invalid UNORDINARY_ENV. Expected development, staging or production."
        )


def staging_hostname() -> str | None:
    """Validate the web deployment before any storage is opened."""
    if os.getenv("UNORDINARY_ENV", "development") != "staging":
        require_development_environment()
        if os.getenv("RENDER") == "true":
            raise RuntimeError("The Render web service requires explicit staging configuration.")
        return None

    if (os.getenv("UNORDINARY_AUTH_PROVIDER") != "descope"
            or os.getenv("UNORDINARY_HOUSEHOLD_AUTH", "1") != "1"
            or os.getenv("UNORDINARY_PRIVATE_CATALOG") != "1"
            or video_uploads_enabled()):
        raise RuntimeError("Staging requires Descope, household authentication, a private catalog and disabled uploads.")
    dsn = os.getenv("DATABASE_URL", "")
    database = urlsplit(dsn)
    if not dsn.startswith(("postgres://", "postgresql://")) or not database.hostname or not database.path.strip("/"):
        raise RuntimeError("Staging requires a PostgreSQL DATABASE_URL.")
    host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "")
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.onrender\.com", host):
        raise RuntimeError("Staging requires the service's exact RENDER_EXTERNAL_HOSTNAME.")
    return host
