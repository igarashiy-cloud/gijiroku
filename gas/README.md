# gijiroku (GAS 版)

Google Apps Script で、社内メンバーのカレンダーから社外アポを抽出する版です。

## なぜ GAS か

- コードが **Google 側で実行**されるため、外部環境のネットワーク制限を受けません。
- 実行アカウント自身の権限でカレンダーを読むので、**サービスアカウント鍵もドメイン全体委任も不要**。
- スプレッドシート出力 / Web アプリ一覧が**ホスティング不要**で社内配布できます。

## 前提（重要）

GAS が読めるのは「**実行するあなたのアカウントに共有されているカレンダー**」です。

- 社内カレンダーが「**予定の詳細をすべて表示**」で共有 → メールIDを渡すだけでタイトルまで読めます（判定可）。
- 「**予定あり/なしのみ**（free/busy）」共有だと**タイトルが取れず判定できません**。
- 全社を**自動列挙**する場合のみ、Admin SDK（Directory API）と管理者権限が必要です。

## セットアップ

### 1. プロジェクト作成

[script.google.com](https://script.google.com) で新規プロジェクトを作り、このフォルダの
`Code.gs` / `Classifier.gs` / `Dashboard.html` を貼り付けます。
（[clasp](https://github.com/google/clasp) を使う場合は `appsscript.json` ごと push）

### 2. 設定

`Code.gs` 冒頭の `CONFIG` を編集:

```js
var CONFIG = {
  companyDomains: ['uuum.jp'],          // 自社ドメイン
  targetMode: 'list',                    // 'list' or 'all'
  targetEmails: ['sato@uuum.jp', ...],   // 対象メンバー
  daysBack: 7, daysForward: 30,
  ...
};
```

### 3. 実行（スプレッドシート出力）

エディタで `run` を選択して実行 → 初回は権限承認 → シート「社外アポ一覧」に書き出されます。
スプレッドシートに紐づけて使うと、メニュー「社外アポ > いま抽出する」からも実行できます。

### 4. Web アプリとして公開（任意）

「デプロイ > 新しいデプロイ > 種類: ウェブアプリ」。
`appsscript.json` で `executeAs: USER_DEPLOYING` / `access: DOMAIN`（社内限定）に設定済み。
発行された URL を開くとダッシュボード（検索・確度/担当者フィルタ・ソート）が表示されます。

### 5. 定期実行（任意）

「トリガー > トリガーを追加 > 関数: run / 時間主導型」で毎朝自動更新などが可能です。

## `targetMode: 'all'`（全社自動列挙）を使う場合

1. エディタ「サービス」＋ から **Admin SDK API** を追加（識別子 `AdminDirectory`）。
2. 実行アカウントに Directory 読み取り権限（管理者ロール）が必要。
3. `appsscript.json` の `admin.directory.user.readonly` スコープを承認。

## 判定ロジックのテスト

`Classifier.gs` は node でもテストできます（Python 版と同一挙動を確認済み）:

```bash
node gas/classifier.test.js   # 18 passed
```
