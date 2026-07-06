"""Slack 議事録メッセージのパーサ。

議事録は以下の定型フォーマット（FMT）で投稿される前提:

    @担当メンション
    記録日時：2026/07/01 15:30
    打ち合わせ日時：2026/07/01 14:00
    件名：初回商談
    目的：サービス紹介
    取引先：ALTEX ASIA株式会社
    商談：新規
    フェーズ：初回接触
    名前：田中様
    URL：https://example.com/deal/123
    コメント：先方はコスト面を懸念

    合意事項：
    - 見積もりを今週中に提出

    ネクストアクション：
    - 提案書の作成（担当: 佐藤）

    リマインド日：2026/07/08

「取引先：」を社名（グルーピングキー）として抽出する。コメント / 合意事項 /
ネクストアクション のように値が複数行に渡るフィールドは、次のラベルが現れるまでを
値として束ねる。ラベルの区切りは全角「：」/半角「:」の両方を許容する。

外部 API に依存しない純粋関数として実装し、単体テスト可能にする。
"""

from __future__ import annotations

import re

from .models import Minutes

# (ラベル文字列, Minutes のフィールド名)。ラベルは正規化前の表記で列挙する。
# 別表記のあるラベルは複数エントリを置く。
_LABELS: tuple[tuple[str, str], ...] = (
    ("記録日時", "recorded_at"),
    ("打ち合わせ日時", "meeting_at"),
    ("打合せ日時", "meeting_at"),
    ("打合わせ日時", "meeting_at"),
    ("件名", "subject"),
    ("目的", "purpose"),
    ("取引先", "company"),
    ("商談", "deal"),
    ("フェーズ", "phase"),
    ("名前", "contact_name"),
    ("URL", "url"),
    ("コメント", "comment"),
    ("合意事項", "agreements"),
    ("ネクストアクション", "next_actions"),
    ("ネクスト", "next_actions"),
    ("リマインド日", "remind_date"),
    ("リマインド", "remind_date"),
)

# 長いラベルを優先してマッチさせる（例: 「打ち合わせ日時」を「日時」より先に）。
_LABELS_SORTED = sorted(_LABELS, key=lambda kv: len(kv[0]), reverse=True)
_LABEL_TO_FIELD = {label: field for label, field in _LABELS_SORTED}

# 行頭のラベル + 区切り + 値。ラベルとコロンの間の空白も許容。
_LABEL_RE = re.compile(
    r"^\s*(?:[*_]{0,2})(" + "|".join(re.escape(l) for l, _ in _LABELS_SORTED) + r")"
    r"(?:[*_]{0,2})\s*[:：]\s*(.*)$"
)

# Slack のメンション表記 <@U123> / <!subteam> / @name を担当として拾う。
_MENTION_RE = re.compile(r"^\s*(?:<@[\w]+>|<!subteam\^[\w|]+>|@\S+)")


def unescape_slack(text: str) -> str:
    """Slack が付与する HTML エンティティを元に戻す（&amp; などを復元）。"""
    if not text:
        return ""
    return (
        text.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
    )


def parse(text: str | None) -> Minutes | None:
    """1 件のメッセージ本文を議事録としてパースする。

    「取引先」ラベルが存在するメッセージのみを議事録とみなす。見つからなければ
    ``None`` を返す（＝一覧に載せない）。

    Returns:
        取引先が取れた場合は Minutes、そうでなければ None。
    """
    if not text:
        return None
    text = unescape_slack(text)
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")

    values: dict[str, list[str]] = {}
    owner = ""
    current: str | None = None
    seen_label = False

    for raw in lines:
        m = _LABEL_RE.match(raw)
        if m:
            field = _LABEL_TO_FIELD[m.group(1)]
            val = m.group(2).strip()
            bucket = values.setdefault(field, [])
            if val:
                bucket.append(val)
            current = field
            seen_label = True
            continue

        stripped = raw.strip()
        if not seen_label:
            # ラベルより前のヘッダ領域。最初のメンション行を担当として拾う。
            if stripped and not owner and _MENTION_RE.match(stripped):
                owner = stripped
            continue

        # ラベル以降の非ラベル行は、直前フィールドの値の続き（複数行）として束ねる。
        if current is not None and stripped:
            values[current].append(stripped)

    company = _join(values.get("company"))
    if not company:
        return None  # 議事録フォーマットではない

    return Minutes(
        company=company,
        subject=_join(values.get("subject")),
        purpose=_join(values.get("purpose")),
        deal=_join(values.get("deal")),
        phase=_join(values.get("phase")),
        contact_name=_join(values.get("contact_name")),
        url=_join(values.get("url")),
        comment=_join(values.get("comment")),
        agreements=_join(values.get("agreements")),
        next_actions=_join(values.get("next_actions")),
        remind_date=_join(values.get("remind_date")),
        recorded_at=_join(values.get("recorded_at")),
        meeting_at=_join(values.get("meeting_at")),
        owner=owner,
    )


def _join(parts: list[str] | None) -> str:
    if not parts:
        return ""
    return "\n".join(parts).strip()
