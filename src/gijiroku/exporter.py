"""抽出結果を JSON として書き出す。"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Iterable

from .calendar_fetcher import Appointment


def write_json(
    path: str,
    appointments: Iterable[Appointment],
    *,
    errors: list[dict] | None = None,
    meta: dict | None = None,
) -> dict:
    """appointments を JSON ファイルへ書き出し、書き出した payload を返す。"""
    appts = list(appointments)
    # 開始時刻でソート。
    appts.sort(key=lambda a: (a.start or "", a.owner))

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(appts),
        "meta": meta or {},
        "errors": errors or [],
        "appointments": [a.to_dict() for a in appts],
    }

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return payload
