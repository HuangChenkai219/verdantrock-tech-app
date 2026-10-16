"""Read credentials without logging them or changing the process environment."""
import os
from pathlib import Path

from dotenv import dotenv_values

DEFAULT_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


class EnvironmentReadError(Exception):
    """Fixed message: file contents and decoder exceptions must stay private."""


def read_credential(variable: str, dotenv_path: str | Path | None = None) -> str | None:
    """Prefer an existing environment variable, then the explicit project .env.

    No parent-directory discovery, variable interpolation or shell execution.
    Only the requested credential is returned; other .env entries are not applied.
    An explicitly empty environment variable disables the file fallback.
    """
    value = os.getenv(variable)
    if value is None:
        path = Path(dotenv_path) if dotenv_path is not None else DEFAULT_ENV_PATH
        try:
            value = dotenv_values(path, encoding="utf-8-sig", interpolate=False).get(variable)
        except (OSError, UnicodeError):
            raise EnvironmentReadError("dotenv_read_error") from None
    return value.strip() if value is not None else None
