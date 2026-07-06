"""Slack Web API クライアント（Bot トークン）。

`conversations.history` でチャンネルのメッセージを取得する軽量クライアント。
標準ライブラリの urllib のみで実装し、追加依存を増やさない。

前提:
  - Slack App を対象ワークスペースにインストール済み。
  - Bot トークン（xoxb-...）に以下のスコープ:
      channels:history / groups:history（対象がプライベートなら後者）
      channels:read / groups:read（チャンネル名の解決に使用）
  - Bot を対象チャンネルに招待済み（/invite）。
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Iterator

_API_BASE = "https://slack.com/api/"


class SlackError(RuntimeError):
    """Slack API がエラー（ok=false 等）を返したとき。"""


class SlackClient:
    def __init__(self, token: str, *, timeout: float = 30.0, max_retries: int = 4):
        if not token:
            raise SlackError("Slack トークンが空です。")
        self._token = token
        self._timeout = timeout
        self._max_retries = max_retries

    def _get(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        url = f"{_API_BASE}{method}?{query}"
        req = urllib.request.Request(
            url, headers={"Authorization": f"Bearer {self._token}"}
        )
        attempt = 0
        while True:
            try:
                with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                # レート制限は Retry-After に従って待って再試行。
                if exc.code == 429 and attempt < self._max_retries:
                    wait = int(exc.headers.get("Retry-After", "1") or "1")
                    time.sleep(max(1, wait))
                    attempt += 1
                    continue
                raise SlackError(f"{method}: HTTP {exc.code}") from exc
            except urllib.error.URLError as exc:
                if attempt < self._max_retries:
                    time.sleep(2 ** attempt)
                    attempt += 1
                    continue
                raise SlackError(f"{method}: {exc.reason}") from exc

            if not data.get("ok"):
                error = data.get("error", "unknown_error")
                # ok=false のレート制限もまれにあるので同様に扱う。
                if error == "ratelimited" and attempt < self._max_retries:
                    time.sleep(2 ** attempt)
                    attempt += 1
                    continue
                raise SlackError(f"{method}: {error}")
            return data

    def conversations_history(
        self, channel: str, *, oldest: str | None = None, page_limit: int = 200
    ) -> Iterator[dict[str, Any]]:
        """チャンネルのメッセージを新しい順に列挙（cursor ページング対応）。"""
        cursor = None
        while True:
            data = self._get(
                "conversations.history",
                {
                    "channel": channel,
                    "oldest": oldest,
                    "limit": page_limit,
                    "cursor": cursor,
                },
            )
            for message in data.get("messages", []):
                yield message
            cursor = (data.get("response_metadata") or {}).get("next_cursor")
            if not cursor:
                break

    def conversations_info(self, channel: str) -> str:
        """チャンネル名を返す（取得失敗時は channel ID をそのまま返す）。"""
        try:
            data = self._get("conversations.info", {"channel": channel})
        except SlackError:
            return channel
        return (data.get("channel") or {}).get("name") or channel

    def get_permalink(self, channel: str, message_ts: str) -> str:
        """メッセージへの permalink を返す（失敗時は空文字）。"""
        if not message_ts:
            return ""
        try:
            data = self._get(
                "chat.getPermalink", {"channel": channel, "message_ts": message_ts}
            )
        except SlackError:
            return ""
        return data.get("permalink", "") or ""
