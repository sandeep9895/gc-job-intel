"""Versioned prompt files: demo/prompts/<version>/<name>.txt. Pick a version with PROMPT_VERSION."""
import os

PROMPT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "prompts")


def available_versions():
    return sorted(d for d in os.listdir(PROMPT_DIR) if os.path.isdir(os.path.join(PROMPT_DIR, d)))


def load(name, version=None):
    version = version or os.environ.get("PROMPT_VERSION", "v1")
    path = os.path.join(PROMPT_DIR, version, f"{name}.txt")
    if not os.path.isfile(path):
        raise FileNotFoundError(f"prompt {name!r} not found for version {version!r}")
    with open(path, encoding="utf-8") as f:
        return f.read()


def render(name, version=None, **values):
    """Fill {placeholders}. Values are inserted as-is, so braces inside a resume are safe."""
    return load(name, version).format(**values)
