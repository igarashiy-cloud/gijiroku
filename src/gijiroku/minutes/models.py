"""議事録 1 件を表すデータモデル。"""

from __future__ import annotations

import unicodedata
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Minutes:
    """Slack から抽出した議事録 1 件。

    グルーピングキーは ``company``（取引先＝社名）。表示は原文の ``company`` を、
    フォルダ分け（同一社名の集約）には正規化した ``company_key`` を使う。
    """

    company: str  # 取引先（社名）— 表示用の原文
    subject: str = ""  # 件名
    purpose: str = ""  # 目的
    deal: str = ""  # 商談
    phase: str = ""  # フェーズ
    contact_name: str = ""  # 名前（先方担当）
    url: str = ""  # URL
    comment: str = ""  # コメント
    agreements: str = ""  # 合意事項
    next_actions: str = ""  # ネクストアクション
    remind_date: str = ""  # リマインド日
    recorded_at: str = ""  # 記録日時
    meeting_at: str = ""  # 打ち合わせ日時
    owner: str = ""  # 担当メンション（記録者）

    # --- Slack 由来のメタ情報（fetcher が付与） ---
    channel: str = ""  # チャンネル名（無ければ ID）
    channel_id: str = ""
    ts: str = ""  # Slack メッセージの ts
    permalink: str = ""  # メッセージへの直リンク

    # --- 派生 ---
    company_key: str = ""  # 社名の正規化キー（グルーピング用）

    def __post_init__(self) -> None:
        if not self.company_key:
            self.company_key = normalize_company(self.company)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_company(company: str | None) -> str:
    """社名を集約用のキーに正規化する。

    全角/半角・大文字小文字を吸収し、前後の空白や敬称（様/御中）を落とす。
    表示は原文のままにし、これは「同じ会社を 1 フォルダにまとめる」判定にのみ使う。
    """
    if not company:
        return "未分類"
    key = unicodedata.normalize("NFKC", company).strip()
    for suffix in ("御中", "様"):
        if key.endswith(suffix):
            key = key[: -len(suffix)].strip()
    # 連続空白を 1 個に畳む。
    key = " ".join(key.split())
    return key.casefold() or "未分類"
