"""Deployment policy shared by the local web service and media worker."""
import os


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
