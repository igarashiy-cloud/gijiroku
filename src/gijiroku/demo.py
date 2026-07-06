"""認証情報なしで動作確認するためのデモ用サンプルデータ。

実際の Calendar API レスポンス相当のイベント辞書を生成し、抽出パイプラインに流す。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .calendar_fetcher import Appointment, extract_from_event
from .classifier import ClassificationConfig


def _dt(day_offset: int, hour: int) -> str:
    base = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    return (base + timedelta(days=day_offset, hours=hour)).isoformat()


def _event(summary, day, hour, *, attendees=None, organizer=None, location=""):
    return {
        "id": f"demo-{abs(hash((summary, day, hour))) % 100000}",
        "summary": summary,
        "start": {"dateTime": _dt(day, hour)},
        "end": {"dateTime": _dt(day, hour + 1)},
        "location": location,
        "htmlLink": "https://calendar.google.com/event?demo",
        "attendees": [{"email": e} for e in (attendees or [])],
        "organizer": {"email": organizer} if organizer else {},
    }


# (owner, event) のサンプル群。
SAMPLE = [
    (
        "sato@uuum.jp",
        _event("<社外>ALTEX ASIA株式会社様_初回商談", 1, 10,
               attendees=["sato@uuum.jp", "tanaka@altexasia.com"], location="先方オフィス"),
    ),
    (
        "sato@uuum.jp",
        _event("【社外】LINEヤフー株式会社_持田様", 2, 14,
               attendees=["sato@uuum.jp", "mochida@lycorp.co.jp"]),
    ),
    (
        "suzuki@uuum.jp",
        _event("確定<社外>辰馬酒造　大西様", 3, 15, location="オンライン"),
    ),
    (
        "suzuki@uuum.jp",
        # 「社外」記載なし・社外ゲストあり → confirmed
        _event("キックオフ 打ち合わせ", 4, 11,
               attendees=["suzuki@uuum.jp", "kimura@partner.co.jp"]),
    ),
    (
        "takahashi@uuum.jp",
        # 「社外」記載なし・ゲストなし・会社名＋様＋商談 → estimated
        _event("株式会社サンプル 山田様 商談", 5, 13),
    ),
    (
        "takahashi@uuum.jp",
        # 社内予定 → 除外されるべき
        _event("社内定例MTG", 1, 9, attendees=["takahashi@uuum.jp", "sato@uuum.jp"]),
    ),
    (
        "sato@uuum.jp",
        # ただの作業時間 → 除外
        _event("資料作成", 2, 16),
    ),
]


def generate(cfg: ClassificationConfig | None = None) -> list[Appointment]:
    cfg = cfg or ClassificationConfig(company_domains=("uuum.jp",))
    results: list[Appointment] = []
    for owner, event in SAMPLE:
        appt = extract_from_event(owner, event, cfg)
        if appt is not None:
            results.append(appt)
    return results
