"""議事録パーサ / グルーピングの単体テスト。外部 API に依存しない。"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from gijiroku.minutes.exporter import build_groups  # noqa: E402
from gijiroku.minutes.models import normalize_company  # noqa: E402
from gijiroku.minutes.parser import parse  # noqa: E402


FMT = """<@U01SATO>
記録日時：2026/06/28 15:40
打ち合わせ日時：2026/06/28 14:00
件名：初回商談
目的：サービス概要のご紹介
取引先：ALTEX ASIA株式会社
商談：新規
フェーズ：初回接触
名前：田中様
URL：https://example.com/deal/altex-01
コメント：コスト面を懸念。

合意事項：
- 見積もりを今週中に提出
- 導入事例を共有

ネクストアクション：
- 提案書ドラフト作成（担当: 佐藤）

リマインド日：2026/07/05"""


# --- 基本パース ---------------------------------------------------------------

def test_parse_extracts_all_fields():
    m = parse(FMT)
    assert m is not None
    assert m.company == "ALTEX ASIA株式会社"
    assert m.subject == "初回商談"
    assert m.purpose == "サービス概要のご紹介"
    assert m.deal == "新規"
    assert m.phase == "初回接触"
    assert m.contact_name == "田中様"
    assert m.url == "https://example.com/deal/altex-01"
    assert m.recorded_at == "2026/06/28 15:40"
    assert m.meeting_at == "2026/06/28 14:00"
    assert m.remind_date == "2026/07/05"
    assert m.owner == "<@U01SATO>"


def test_parse_multiline_fields_are_joined():
    m = parse(FMT)
    assert "見積もりを今週中に提出" in m.agreements
    assert "導入事例を共有" in m.agreements
    assert m.agreements.count("\n") == 1  # 2 行が束ねられている
    assert m.next_actions.startswith("- 提案書ドラフト作成")


def test_取引先なしは議事録とみなさない():
    assert parse("今日の定例は 15:00 からに変更です。よろしくお願いします。") is None
    assert parse("") is None
    assert parse(None) is None


# --- 表記ゆれ -----------------------------------------------------------------

def test_半角コロンでも取れる():
    m = parse("取引先: 株式会社サンプル\n件名: 商談")
    assert m is not None
    assert m.company == "株式会社サンプル"
    assert m.subject == "商談"


def test_slackエンティティを復元():
    m = parse("取引先：A&amp;B株式会社\nURL：https://x/?a=1&amp;b=2")
    assert m.company == "A&B株式会社"
    assert m.url == "https://x/?a=1&b=2"


# --- 社名正規化 ---------------------------------------------------------------

def test_normalize_company_strips_honorifics_and_case():
    assert normalize_company("ALTEX ASIA株式会社 様") == normalize_company("altex asia株式会社")
    assert normalize_company("株式会社サンプル御中") == normalize_company("株式会社サンプル")
    assert normalize_company("") == "未分類"
    assert normalize_company(None) == "未分類"


# --- グルーピング -------------------------------------------------------------

def test_build_groups_merges_same_company():
    a = parse(FMT)                     # ALTEX ASIA株式会社
    b = parse(FMT.replace("初回商談", "提案フォロー"))  # 同じ社名の別議事録
    c = parse("取引先：LINEヤフー株式会社\n件名：定例")
    groups = build_groups([a, b, c])
    # 件数の多い順 → ALTEX(2) が先頭
    assert groups[0]["company"] == "ALTEX ASIA株式会社"
    assert groups[0]["count"] == 2
    assert len(groups) == 2
    companies = {g["company"] for g in groups}
    assert companies == {"ALTEX ASIA株式会社", "LINEヤフー株式会社"}
