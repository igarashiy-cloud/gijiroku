"""議事録抽出の設定ファイル (config.minutes.yaml) の読み込み。"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

import yaml


@dataclass
class MinutesConfig:
    # --- Slack 認証 ---
    # トークンは環境変数から読むのを推奨（token_env）。直書き（token）も可だが
    # その config はコミットしないこと。
    token: str = ""
    token_env: str = "SLACK_BOT_TOKEN"

    # --- 対象チャンネル（4つの議事録チャンネルの ID を並べる） ---
    channels: list[str] = field(default_factory=list)

    # --- 取得範囲 ---
    days_back: int = 180  # 何日前まで遡るか。0 以下で無制限。

    # --- 挙動 ---
    include_permalink: bool = True

    # --- 出力 ---
    output_json: str = "data/minutes.json"

    def resolve_token(self) -> str:
        """実際に使うトークンを返す。token 直書き > 環境変数 の順。"""
        if self.token:
            return self.token
        if self.token_env:
            return os.environ.get(self.token_env, "")
        return ""

    @classmethod
    def load(cls, path: str) -> "MinutesConfig":
        with open(path, "r", encoding="utf-8") as f:
            raw: dict[str, Any] = yaml.safe_load(f) or {}
        return cls.from_dict(raw)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "MinutesConfig":
        slack = raw.get("slack", {}) or {}
        window = raw.get("window", {}) or {}
        output = raw.get("output", {}) or {}

        return cls(
            token=slack.get("token", "") or "",
            token_env=slack.get("token_env", "SLACK_BOT_TOKEN"),
            channels=list(slack.get("channels", []) or []),
            days_back=int(window.get("days_back", 180)),
            include_permalink=bool(raw.get("include_permalink", True)),
            output_json=output.get("json", "data/minutes.json"),
        )


def resolve_path(base_config_path: str, maybe_relative: str) -> str:
    """config ファイルからの相対パスを絶対パスに解決する。"""
    if os.path.isabs(maybe_relative):
        return maybe_relative
    base_dir = os.path.dirname(os.path.abspath(base_config_path))
    return os.path.normpath(os.path.join(base_dir, maybe_relative))
