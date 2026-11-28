"""Raw-text extra FDS keywords in the Edit Activation Controls dialog."""
from __future__ import annotations

from typing import Any, Dict, List


def extras_to_text(extras: Dict[str, str]) -> str:
    return "\n".join(f"{k}={v}" for k, v in extras.items())


def text_to_extras(text: str) -> Dict[str, str]:
    """Parse ``KEY=value`` lines (blank lines ignored) into ``{KEY: raw text}``."""
    out: Dict[str, str] = {}
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip().rstrip(",")
        if not line:
            continue
        key, eq, value = line.partition("=")
        if not eq or not key.strip() or not value.strip():
            raise ValueError(f"Line {n} is not KEY=value: {line}")
        out[key.strip().upper()] = value.strip()
    return out


def typed_keys(extras: Dict[str, str], entity: Any) -> List[str]:
    """Keywords in *extras* that *entity* already has a typed field for (those cannot be raw text)."""
    if entity is None:
        return []
    fields = type(entity).model_fields
    return [k for k in extras if k.split("(")[0].lower() in fields and k.split("(")[0].lower() not in ("fds_extra", "tags", "enabled")]
