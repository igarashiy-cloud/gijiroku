"""議事録抽出のコマンドラインエントリポイント。

使い方:
    # 認証なしでパイプライン & ダッシュボードを確認
    python -m gijiroku.minutes --demo

    # 本番: config.minutes.yaml と Slack トークンを用意して実行
    SLACK_BOT_TOKEN=xoxb-... python -m gijiroku.minutes --config config.minutes.yaml
"""

from __future__ import annotations

import argparse

from .config import MinutesConfig, resolve_path
from .exporter import write_json


def _run_demo(output_json: str) -> int:
    from .demo import generate

    minutes = generate()
    payload = write_json(
        output_json,
        minutes,
        meta={"mode": "demo", "note": "サンプル議事録（認証なし）"},
    )
    print(
        f"[demo] {payload['count']} 件の議事録 / {payload['company_count']} 社 → {output_json}"
    )
    for g in payload["groups"]:
        print(f"  ■ {g['company']}（{g['count']} 件）")
        for item in g["items"]:
            when = (item.get("meeting_at") or item.get("recorded_at") or "")[:16]
            print(f"      - {when}  {item.get('subject','')}  [{item.get('phase','')}]")
    return 0


def _run_live(config_path: str) -> int:
    from .fetcher import fetch_channels
    from .slack_client import SlackClient

    cfg = MinutesConfig.load(config_path)
    output_json = resolve_path(config_path, cfg.output_json)

    if not cfg.channels:
        raise SystemExit("対象チャンネルが 0 件です。config の slack.channels を確認してください。")
    token = cfg.resolve_token()
    if not token:
        raise SystemExit(
            f"Slack トークンが未設定です。環境変数 {cfg.token_env} か config の slack.token を設定してください。"
        )

    print(f"対象 {len(cfg.channels)} チャンネル / 遡り {cfg.days_back} 日")
    client = SlackClient(token)
    minutes, errors = fetch_channels(
        client,
        cfg.channels,
        days_back=cfg.days_back,
        include_permalink=cfg.include_permalink,
    )
    for err in errors:
        print(f"  ERROR {err['channel']}: {err['error']}")

    payload = write_json(
        output_json,
        minutes,
        errors=errors,
        meta={"mode": "live", "channels": len(cfg.channels), "days_back": cfg.days_back},
    )
    print(
        f"完了: {payload['count']} 件 / {payload['company_count']} 社 → {output_json}"
        f"（エラー {len(errors)} 件）"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="gijiroku.minutes",
        description="Slack の議事録チャンネルから議事録を抽出し、社名でまとめて一覧化する。",
    )
    parser.add_argument(
        "--config", default="config.minutes.yaml", help="設定ファイル (YAML)"
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="認証なしでサンプル議事録を生成（動作確認用）",
    )
    parser.add_argument(
        "--out",
        default="data/minutes.json",
        help="デモ時の出力先 JSON",
    )
    args = parser.parse_args(argv)

    if args.demo:
        return _run_demo(args.out)
    return _run_live(args.config)


if __name__ == "__main__":
    raise SystemExit(main())
