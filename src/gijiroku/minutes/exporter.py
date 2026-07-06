"""抽出した議事録を JSON として書き出す（社名グルーピング付き）。"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Iterable

from .models import Minutes, normalize_company


def build_groups(minutes: Iterable[Minutes]) -> list[dict]:
    """社名（company_key）でまとめたグループ一覧を作る。

    各グループの表示名は、そのキーで最初に現れた原文の社名を採用する。
    件数の多い順、次に社名順で並べる。
    """
    groups: dict[str, dict] = {}
    for m in minutes:
        key = m.company_key or normalize_company(m.company)
        g = groups.get(key)
        if g is None:
            g = {"company_key": key, "company": m.company, "count": 0, "items": []}
            groups[key] = g
        g["items"].append(m.to_dict())
        g["count"] += 1

    # 各グループ内は打ち合わせ日時の新しい順（無ければ記録日時）。
    for g in groups.values():
        g["items"].sort(
            key=lambda d: (d.get("meeting_at") or d.get("recorded_at") or ""),
            reverse=True,
        )

    return sorted(
        groups.values(), key=lambda g: (-g["count"], g["company_key"])
    )


def write_json(
    path: str,
    minutes: Iterable[Minutes],
    *,
    errors: list[dict] | None = None,
    meta: dict | None = None,
) -> dict:
    """議事録を JSON ファイルへ書き出し、書き出した payload を返す。"""
    items = list(minutes)
    groups = build_groups(items)

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(items),
        "company_count": len(groups),
        "meta": meta or {},
        "errors": errors or [],
        "groups": groups,
    }

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return payload
