from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv, find_dotenv


@lru_cache(maxsize=1)
def load_env() -> str | None:
    """Load environment variables from a .env file if present.
    Returns the resolved .env path if found, else None.
    """
    env_path = find_dotenv(usecwd=True)
    if env_path:
        load_dotenv(env_path, override=False)
        return env_path
    # Also try project root .env
    root_env = Path.cwd() / ".env"
    if root_env.exists():
        load_dotenv(str(root_env), override=False)
        return str(root_env)
    return None 