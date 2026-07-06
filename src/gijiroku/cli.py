"""コマンドラインエントリポイント。

使い方:
    # 認証なしでパイプライン & ダッシュボードを確認
    python -m gijiroku --demo

    # 本番: config.yaml と service-account.json を用意して実行
    python -m gijiroku --config config.yaml
"""

from __future__ import annotations

import argparse
import sys

from .config import AppConfig, resolve_path
from .exporter import write_json


def _run_demo(output_json: str) -> int:
    from .classifier import ClassificationConfig
    from .demo import generate

    cfg = ClassificationConfig(company_domains=("uuum.jp",))
    appts = generate(cfg)
    payload = write_json(
        output_json,
        appts,
        meta={"mode": "demo", "note": "サンプルデータ（認証なし）"},
    )
    print(f"[demo] {payload['count']} 件の社外アポを抽出 → {output_json}")
    for a in appts:
        print(f"  - [{a.confidence}] {a.start[:16]}  {a.owner}  {a.title}")
    return 0


def _resolve_targets(cfg: AppConfig) -> list[str]:
    if cfg.target_mode == "all":
        from . import google_client

        if not cfg.admin_impersonate:
            raise SystemExit(
                "target mode=all には auth.admin_impersonate（管理者メール）が必要です。"
            )
        directory = google_client.build_directory_service(
            cfg.service_account_file, cfg.admin_impersonate
        )
        return list(google_client.list_domain_users(directory))
    return list(cfg.target_users)


def _run_live(config_path: str) -> int:
    from .calendar_fetcher import fetch_for_user, time_window

    cfg = AppConfig.load(config_path)
    cfg.service_account_file = resolve_path(config_path, cfg.service_account_file)
    output_json = resolve_path(config_path, cfg.output_json)

    users = _resolve_targets(cfg)
    if not users:
        raise SystemExit("対象ユーザーが 0 件です。config の targets を確認してください。")

    time_min, time_max = time_window(cfg.days_back, cfg.days_forward)
    print(f"対象 {len(users)} 名 / 期間 {time_min[:10]} 〜 {time_max[:10]}")

    all_appts = []
    errors: list[dict] = []
    for i, user in enumerate(users, 1):
        try:
            appts = fetch_for_user(
                cfg.service_account_file, user, time_min, time_max, cfg.classification
            )
            all_appts.extend(appts)
            print(f"  [{i}/{len(users)}] {user}: {len(appts)} 件")
        except Exception as exc:  # 個別ユーザーの失敗は握りつぶして続行
            errors.append({"user": user, "error": str(exc)})
            print(f"  [{i}/{len(users)}] {user}: ERROR {exc}", file=sys.stderr)

    payload = write_json(
        output_json,
        all_appts,
        errors=errors,
        meta={
            "mode": "live",
            "users": len(users),
            "window": {"min": time_min, "max": time_max},
        },
    )
    print(f"完了: {payload['count']} 件 → {output_json}（エラー {len(errors)} 件）")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="gijiroku",
        description="社内メンバーの Google カレンダーから社外アポを抽出する。",
    )
    parser.add_argument("--config", default="config.yaml", help="設定ファイル (YAML)")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="認証なしでサンプルデータを生成（動作確認用）",
    )
    parser.add_argument(
        "--out",
        default="data/appointments.json",
        help="デモ時の出力先 JSON",
    )
    args = parser.parse_args(argv)

    if args.demo:
        return _run_demo(args.out)
    return _run_live(args.config)


if __name__ == "__main__":
    raise SystemExit(main())
