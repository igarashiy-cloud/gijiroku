"""社外アポ判定ロジック。

例（すべてタイトルに「社外」を含む）:
    <社外>ALTEX ASIA株式会社様_初回商談
    【社外】LINEヤフー株式会社_持田様
    確定<社外>辰馬酒造　大西様

主シグナルはタイトルの「社外」。加えて、社外ドメインのゲスト有無（最も確実）や
会社名接尾辞・敬称・商談語などの補助ヒューリスティックで「推定」も拾えるようにする。

外部 API に依存しない純粋関数として実装し、単体でテスト可能にしている。
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Iterable, Sequence


# --- 判定パラメータ（config から上書き可能） ---------------------------------

# タイトルにこれらのいずれかを含めば「社外」と断定する。
DEFAULT_STRONG_KEYWORDS: tuple[str, ...] = ("社外",)

# 会社名の接尾辞・接頭辞（法人格）。補助シグナル。
COMPANY_MARKERS: tuple[str, ...] = (
    "株式会社",
    "有限会社",
    "合同会社",
    "合資会社",
    "合名会社",
    "一般社団法人",
    "公益社団法人",
    "一般財団法人",
    "特定非営利活動法人",
    "医療法人",
    "学校法人",
    "co.,ltd",
    "co., ltd",
    "inc.",
    "inc ",
    "ltd.",
    "corp.",
    "k.k.",
)

# 商談・面談を示す語。補助シグナル。
MEETING_WORDS: tuple[str, ...] = (
    "商談",
    "アポ",
    "打ち合わせ",
    "打合せ",
    "打合わせ",
    "面談",
    "訪問",
    "会食",
    "ヒアリング",
    "キックオフ",
    "mtg",
    "meeting",
)

# 敬称。補助シグナル（「様」は社外相手を強く示唆）。
HONORIFICS: tuple[str, ...] = ("様",)

# 社内ミーティングを示唆し、社外ではないと下げる語。
DEFAULT_NEGATIVE_KEYWORDS: tuple[str, ...] = (
    "社内",
    "1on1",
    "1on 1",
    "定例",
    "全社",
    "部会",
    "ランチ",
)

# 推定（弱シグナルの合算）で社外とみなすスコア閾値。
DEFAULT_SCORE_THRESHOLD: int = 3


@dataclass(frozen=True)
class ClassificationConfig:
    """判定の挙動を制御する設定。"""

    company_domains: tuple[str, ...] = ()
    strong_keywords: tuple[str, ...] = DEFAULT_STRONG_KEYWORDS
    negative_keywords: tuple[str, ...] = DEFAULT_NEGATIVE_KEYWORDS
    score_threshold: int = DEFAULT_SCORE_THRESHOLD

    @classmethod
    def from_dict(cls, data: dict | None) -> "ClassificationConfig":
        data = data or {}

        def _norm_domains(values: Iterable[str]) -> tuple[str, ...]:
            return tuple(d.strip().lower().lstrip("@") for d in values if d and d.strip())

        return cls(
            company_domains=_norm_domains(data.get("company_domains", ())),
            strong_keywords=tuple(data.get("strong_keywords", DEFAULT_STRONG_KEYWORDS)),
            negative_keywords=tuple(
                data.get("negative_keywords", DEFAULT_NEGATIVE_KEYWORDS)
            ),
            score_threshold=int(data.get("score_threshold", DEFAULT_SCORE_THRESHOLD)),
        )


@dataclass(frozen=True)
class Classification:
    """1 件の予定に対する判定結果。"""

    is_external: bool
    confidence: str  # "confirmed"（社外明記）/ "estimated"（推定）/ "none"
    score: int
    reasons: tuple[str, ...] = field(default_factory=tuple)


def _normalize(text: str | None) -> str:
    """全角/半角・大文字小文字を吸収し、括弧類を除去した比較用文字列を返す。"""
    if not text:
        return ""
    # NFKC で <社外> 【社外】〈社外〉 等の括弧差や全角英数を正規化。
    normalized = unicodedata.normalize("NFKC", text)
    return normalized.casefold()


def _email_domain(email: str | None) -> str:
    if not email or "@" not in email:
        return ""
    return email.rsplit("@", 1)[1].strip().lower()


def _is_external_domain(domain: str, company_domains: Sequence[str]) -> bool:
    if not domain:
        return False
    for company in company_domains:
        if domain == company or domain.endswith("." + company):
            return False
    return True


def classify(
    title: str | None,
    attendee_emails: Sequence[str] | None = None,
    organizer_email: str | None = None,
    config: ClassificationConfig | None = None,
) -> Classification:
    """予定 1 件が社外アポかどうかを判定する。

    Args:
        title: 予定のタイトル（summary）。
        attendee_emails: 参加者のメールアドレス一覧。
        organizer_email: 主催者のメールアドレス。
        config: 判定設定。省略時はデフォルト。

    Returns:
        Classification。confidence は
        - "confirmed": タイトルに「社外」等の強キーワード、または社外ドメインのゲストあり
        - "estimated": 弱シグナルの合算がしきい値以上
        - "none": 社外とはみなさない
    """
    cfg = config or ClassificationConfig()
    norm_title = _normalize(title)
    reasons: list[str] = []
    score = 0

    # --- 強シグナル: タイトルの「社外」等 ---
    strong_hit = False
    for kw in cfg.strong_keywords:
        if _normalize(kw) in norm_title:
            reasons.append(f"タイトルに『{kw}』を含む")
            strong_hit = True

    # --- 強シグナル: 社外ドメインのゲスト ---
    external_domains: list[str] = []
    if cfg.company_domains:
        for email in attendee_emails or ():
            domain = _email_domain(email)
            if _is_external_domain(domain, cfg.company_domains):
                external_domains.append(domain)
        org_domain = _email_domain(organizer_email)
        if _is_external_domain(org_domain, cfg.company_domains):
            external_domains.append(org_domain)

    unique_external = sorted(set(external_domains))
    if unique_external:
        reasons.append("社外ドメインの参加者: " + ", ".join(unique_external))

    if strong_hit or unique_external:
        return Classification(
            is_external=True,
            confidence="confirmed",
            score=100,
            reasons=tuple(reasons),
        )

    # --- 弱シグナルの合算（推定） ---
    # 社内を示唆する語があれば早期に除外。
    for kw in cfg.negative_keywords:
        if _normalize(kw) in norm_title:
            return Classification(
                is_external=False,
                confidence="none",
                score=0,
                reasons=(f"社内を示唆する『{kw}』を含む",),
            )

    for marker in COMPANY_MARKERS:
        if _normalize(marker) in norm_title:
            score += 2
            reasons.append(f"会社名接尾辞『{marker}』")
            break

    for word in MEETING_WORDS:
        if _normalize(word) in norm_title:
            score += 1
            reasons.append(f"商談語『{word}』")
            break

    for honorific in HONORIFICS:
        if honorific in (title or ""):
            score += 1
            reasons.append(f"敬称『{honorific}』")
            break

    if score >= cfg.score_threshold:
        return Classification(
            is_external=True,
            confidence="estimated",
            score=score,
            reasons=tuple(reasons),
        )

    return Classification(
        is_external=False,
        confidence="none",
        score=score,
        reasons=tuple(reasons),
    )
