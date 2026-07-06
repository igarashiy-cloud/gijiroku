"""Slack 議事録の抽出・社名グルーピング。

Google カレンダー版（社外アポ抽出）と対になる機能。Slack の議事録チャンネルから
定型フォーマットの議事録を拾い、「取引先（社名）」でまとめて一覧化する。
"""

from .models import Minutes, normalize_company
from .parser import parse

__all__ = ["Minutes", "normalize_company", "parse"]
