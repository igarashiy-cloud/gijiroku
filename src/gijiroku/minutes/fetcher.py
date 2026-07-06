"""Slack チャンネルから議事録を取得し、社名でまとめられる形に整える。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .models import Minutes
from .parser import parse
from .slack_client import SlackClient


def oldest_ts(days_back: int, now: datetime | None = None) -> str:
    """`conversations.history` の oldest に渡す Unix 秒（文字列）。0 以下なら無制限。"""
    if days_back <= 0:
        return ""
    now = now or datetime.now(timezone.utc)
    return f"{(now - timedelta(days=days_back)).timestamp():.6f}"


def fetch_channel(
    client: SlackClient,
    channel: str,
    *,
    days_back: int = 180,
    include_permalink: bool = True,
) -> list[Minutes]:
    """1 チャンネル分の議事録を抽出する。議事録FMTでないメッセージは無視。"""
    channel_name = client.conversations_info(channel)
    oldest = oldest_ts(days_back)

    results: list[Minutes] = []
    for message in client.conversations_history(channel, oldest=oldest):
        # bot/subtype 付きのシステムメッセージ等はスキップ（本文があれば拾う）。
        text = message.get("text") or ""
        minutes = parse(text)
        if minutes is None:
            continue

        minutes.channel = channel_name
        minutes.channel_id = channel
        minutes.ts = message.get("ts", "") or ""
        if not minutes.owner:
            user = message.get("user", "")
            minutes.owner = f"<@{user}>" if user else ""
        if include_permalink:
            minutes.permalink = client.get_permalink(channel, minutes.ts)
        results.append(minutes)
    return results


def fetch_channels(
    client: SlackClient,
    channels: list[str],
    *,
    days_back: int = 180,
    include_permalink: bool = True,
) -> tuple[list[Minutes], list[dict]]:
    """複数チャンネルを横断で取得。(議事録一覧, エラー一覧) を返す。

    1 チャンネルの失敗は握りつぶし、他チャンネルの取得を継続する。
    """
    all_minutes: list[Minutes] = []
    errors: list[dict] = []
    for channel in channels:
        try:
            all_minutes.extend(
                fetch_channel(
                    client,
                    channel,
                    days_back=days_back,
                    include_permalink=include_permalink,
                )
            )
        except Exception as exc:  # noqa: BLE001 — 個別失敗は続行
            errors.append({"channel": channel, "error": str(exc)})
    return all_minutes, errors
