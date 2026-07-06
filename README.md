# gijiroku — 社外アポ抽出ツール

社内メンバーの Google カレンダーを横断で読み取り、「社外アポ」らしい予定だけを抽出して一覧表示するツールです。

例（すべてタイトルに「社外」を含む典型パターン）:

```
<社外>ALTEX ASIA株式会社様_初回商談
【社外】LINEヤフー株式会社_持田様
確定<社外>辰馬酒造　大西様
```

## 2つの実装

| 版 | 認証 | 実行場所 | 向いているケース |
|----|------|----------|------------------|
| **GAS 版** (`gas/`) | 実行アカウントの権限（鍵不要） | Google 側 | 社内カレンダーが「詳細表示」で共有済み。手軽・ホスティング不要。**推奨** |
| Python 版 (`src/`) | サービスアカウント + ドメイン全体委任 | 自前環境 | 全社を横断（未共有でも読む）。サーバ運用向き |

> GAS 版は Google 上で動くため外部ネットワーク制限を受けず、対象カレンダーが実行者に
> 共有されていればメールIDを渡すだけで動きます。詳細は [`gas/README.md`](gas/README.md)。

## 仕組み

```
Directory API (全員列挙)          ┐
Calendar API (各人の予定を取得) ──┼─▶ 判定(classifier) ─▶ JSON ─▶ Web 一覧
サービスアカウント + ドメイン全体委任 ┘
```

- **アクセス方式**: サービスアカウント + ドメイン全体委任。バックエンドが各ユーザーになりすまして Calendar を読みます。
- **社外アポ判定** (`src/gijiroku/classifier.py`):
  - **確定** … タイトルに「社外」を含む／社外ドメインのゲストがいる（最も確実）
  - **推定** … 「社外」記載はないが、会社名接尾辞（株式会社 等）＋敬称「様」＋商談語などの合算スコアがしきい値以上
  - 「社内 / 定例 / 1on1」等があれば除外
- **出力**: `data/appointments.json` → `web/index.html`（検索・確度/担当者フィルタ・ソート付き一覧）

## クイックスタート（認証なしで動作確認）

```bash
pip install -r requirements.txt   # PyYAML のみ必須。live 実行時は google 系も。

# サンプルデータで抽出パイプラインを実行
PYTHONPATH=src python -m gijiroku --demo --out web/appointments.json

# ダッシュボードを開く
cd web && python -m http.server 8000   # → http://localhost:8000
```

`web/index.html` は右上の「JSON読込」から任意の `appointments.json` を直接開くこともできます。

## 本番運用の手順

### 1. Google 側の設定（Workspace 管理者が実施）

1. GCP プロジェクトでサービスアカウントを作成し、JSON キーを発行（→ `service-account.json`）。
2. 管理コンソール > セキュリティ > アクセスとデータ管理 > **API の制御** > **ドメイン全体の委任** で、
   サービスアカウントのクライアント ID に以下スコープを許可:
   - `https://www.googleapis.com/auth/calendar.readonly`
   - `https://www.googleapis.com/auth/admin.directory.user.readonly`（全員列挙する場合のみ）

### 2. 設定ファイル

```bash
cp config.example.yaml config.yaml
# service_account_file / company_domains / targets などを編集
```

### 3. 実行

```bash
PYTHONPATH=src python -m gijiroku --config config.yaml
# → data/appointments.json が生成される
cp data/appointments.json web/appointments.json   # ダッシュボードに反映
```

定期実行する場合は cron 等で上記を回してください。

## テスト

```bash
pip install pytest
PYTHONPATH=src pytest -q
```

判定ロジックは外部 API に依存しない純粋関数なので、単体でテスト可能です（`tests/test_classifier.py`）。

## 構成

| パス | 役割 |
|------|------|
| `src/gijiroku/classifier.py` | 社外アポ判定（純粋関数） |
| `src/gijiroku/google_client.py` | サービスアカウント認証 / Directory / Calendar |
| `src/gijiroku/calendar_fetcher.py` | 予定取得 → 抽出 |
| `src/gijiroku/exporter.py` | JSON 出力 |
| `src/gijiroku/cli.py` | エントリポイント（`--demo` / `--config`） |
| `src/gijiroku/demo.py` | 認証なしのサンプルデータ |
| `web/index.html` | 一覧ダッシュボード（単一 HTML） |
| `config.example.yaml` | 設定サンプル |

## セキュリティ上の注意

- `service-account.json` / `config.yaml` は**コミットしないでください**（`.gitignore` 済み）。
- カレンダー本文には社外秘が含まれます。生成した JSON・ダッシュボードの共有範囲に注意してください。
