"""Settings: config.toml, profile.md and .env, all kept in the project folder and never committed."""
import os
import shutil
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("JOBHUNT_HOME") or REPO)
SECRETS = {}  # from .env; kept out of the environment so that agents we start do not inherit them


class UserError(Exception):
    """A problem the user can fix; shown as one line, without a traceback."""


def init():
    """Copy the example files into place. Never overwrites anything."""
    HOME.mkdir(parents=True, exist_ok=True)
    made = []
    for src, name in (("config.toml", "config.toml"), ("profile.md", "profile.md"), ("env", ".env"), ("cv", "cv")):
        target = HOME / name
        if target.exists():
            continue
        source = REPO / "examples" / src
        shutil.copytree(source, target) if source.is_dir() else shutil.copy(source, target)
        if name == ".env":
            target.chmod(0o600)
        made.append(name)
    return made


def load():
    path = HOME / "config.toml"
    if not path.exists():
        raise UserError("No config.toml yet. Run: ./job init")
    try:
        cfg = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        raise UserError(f"config.toml has a mistake in it: {e}") from e
    for section in ("search", "sources", "model", "cv", "notify", "notion", "schedule", "agent"):
        cfg.setdefault(section, {})
    env = HOME / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            key, eq, value = line.partition("=")
            value = value.strip()
            if eq and not key.lstrip().startswith("#"):
                quoted = value[:1] in ("'", '"')
                SECRETS[key.strip()] = value.strip("\"'") if quoted else value.split(" #")[0].strip()
    return cfg


def profile():
    path = HOME / "profile.md"
    if not path.exists():
        raise UserError("No profile.md yet. Run: ./job init")
    return path.read_text(encoding="utf-8")


def secret(name):
    value = SECRETS.get(name) or os.environ.get(name)
    if not value:
        raise UserError(f"{name} is not set. Add it to .env")
    SECRETS[name] = value  # remembered, so that net.py can hide it in error messages
    return value
