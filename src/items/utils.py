import re


def slugify(value: str) -> str:
    """Lowercase, hyphen-separated slug. Pure function — no I/O, easy to unit test."""
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-")
