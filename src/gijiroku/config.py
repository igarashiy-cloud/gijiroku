"""設定ファイル (config.yaml) の読み込み。"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

import yaml

from .classifier import ClassificationConfig


@dataclass
class AppConfig:
    # --- 認証 (サービスアカウント + ドメイン全体委任) ---
    service_account_file: str = "service-account.json"
    # 委任用: ユーザー列挙などに使う管理者アカウント。
    admin_impersonate: str = ""

    # --- 対象メンバー ---
    # "all": Directory API で組織全員を列挙。"list": target_users を使う。
    target_mode: str = "list"
    target_users: list[str] = field(default_factory=list)

    # --- 取得範囲 ---
    days_back: int = 7
    days_forward: int = 30
    calendar_timezone: str = "Asia/Tokyo"

    # --- 判定 ---
    classification: ClassificationConfig = field(default_factory=ClassificationConfig)

    # --- 出力 ---
    output_json: str = "data/appointments.json"

    @classmethod
    def load(cls, path: str) -> "AppConfig":
        with open(path, "r", encoding="utf-8") as f:
            raw: dict[str, Any] = yaml.safe_load(f) or {}
        return cls.from_dict(raw)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "AppConfig":
        auth = raw.get("auth", {}) or {}
        targets = raw.get("targets", {}) or {}
        window = raw.get("window", {}) or {}
        output = raw.get("output", {}) or {}

        return cls(
            service_account_file=auth.get("service_account_file", "service-account.json"),
            admin_impersonate=auth.get("admin_impersonate", ""),
            target_mode=targets.get("mode", "list"),
            target_users=list(targets.get("users", []) or []),
            days_back=int(window.get("days_back", 7)),
            days_forward=int(window.get("days_forward", 30)),
            calendar_timezone=window.get("timezone", "Asia/Tokyo"),
            classification=ClassificationConfig.from_dict(raw.get("classification")),
            output_json=output.get("json", "data/appointments.json"),
        )


def resolve_path(base_config_path: str, maybe_relative: str) -> str:
    """config ファイルからの相対パスを絶対パスに解決する。"""
    if os.path.isabs(maybe_relative):
        return maybe_relative
    base_dir = os.path.dirname(os.path.abspath(base_config_path))
    return os.path.normpath(os.path.join(base_dir, maybe_relative))
