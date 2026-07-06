"""classifier の単体テスト。外部 API に依存しない。"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from gijiroku.classifier import ClassificationConfig, classify  # noqa: E402


CFG = ClassificationConfig(company_domains=("uuum.jp",))


# --- タイトルに「社外」を含む代表例（すべて confirmed になるべき） -----------

def test_example_altex():
    r = classify("<社外>ALTEX ASIA株式会社様_初回商談", config=CFG)
    assert r.is_external is True
    assert r.confidence == "confirmed"


def test_example_lineyahoo():
    r = classify("【社外】LINEヤフー株式会社_持田様", config=CFG)
    assert r.is_external is True
    assert r.confidence == "confirmed"


def test_example_tatsuuma():
    r = classify("確定<社外>辰馬酒造　大西様", config=CFG)
    assert r.is_external is True
    assert r.confidence == "confirmed"


def test_fullwidth_bracket_variants():
    # 〈社外〉や （社外） など括弧の種類が違っても NFKC 正規化で拾う。
    for title in ["〈社外〉A社商談", "（社外）B社様", "[社外] C社 MTG"]:
        r = classify(title, config=CFG)
        assert r.is_external is True, title
        assert r.confidence == "confirmed", title


# --- 社外ドメインのゲストによる confirmed --------------------------------------

def test_external_guest_domain():
    r = classify(
        "打ち合わせ",
        attendee_emails=["taro@uuum.jp", "guest@partner.co.jp"],
        config=CFG,
    )
    assert r.is_external is True
    assert r.confidence == "confirmed"
    assert any("partner.co.jp" in reason for reason in r.reasons)


def test_internal_only_guests_not_confirmed_by_domain():
    r = classify(
        "定例MTG",
        attendee_emails=["a@uuum.jp", "b@uuum.jp"],
        config=CFG,
    )
    assert r.is_external is False


def test_subdomain_of_company_is_internal():
    r = classify(
        "打ち合わせ",
        attendee_emails=["a@mail.uuum.jp"],
        config=CFG,
    )
    assert r.is_external is False


# --- 推定（estimated）: 「社外」記載なしでも会社名＋敬称等で拾う -------------

def test_estimated_company_and_honorific():
    r = classify("株式会社サンプル 山田様 商談", config=CFG)
    assert r.is_external is True
    assert r.confidence == "estimated"


def test_estimated_below_threshold():
    # 会社名だけ（score=2）ではしきい値3に届かない。
    r = classify("株式会社サンプル 資料作成", config=CFG)
    assert r.is_external is False
    assert r.confidence == "none"


# --- 社内予定は除外 -----------------------------------------------------------

def test_internal_meeting_excluded():
    for title in ["社内定例", "1on1 田中さん", "全社ミーティング", "チームランチ"]:
        r = classify(title, config=CFG)
        assert r.is_external is False, title


def test_negative_keyword_beats_weak_signal():
    # 「社内」があれば会社名接尾辞があっても社外にしない。
    r = classify("社内向け 株式会社サンプル 説明会", config=CFG)
    assert r.is_external is False


def test_empty_title():
    r = classify("", config=CFG)
    assert r.is_external is False
    assert r.confidence == "none"


def test_none_title():
    r = classify(None, config=CFG)
    assert r.is_external is False


if __name__ == "__main__":
    import subprocess

    raise SystemExit(subprocess.call(["pytest", "-q", __file__]))
