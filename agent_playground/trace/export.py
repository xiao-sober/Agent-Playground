from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def export_trace(trace: Any, path: str | Path) -> Path:
    trace_path = Path(path)
    trace_path.parent.mkdir(parents=True, exist_ok=True)
    trace_path.write_text(
        json.dumps(trace.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return trace_path
