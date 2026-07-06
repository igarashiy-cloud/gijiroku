"""Google API クライアント (サービスアカウント + ドメイン全体委任)。

前提となる管理者側の設定:
  1. GCP でサービスアカウントを作成し JSON キーを取得。
  2. Google Workspace 管理コンソール > セキュリティ > API制御 > ドメイン全体の委任
     で、サービスアカウントのクライアントIDに以下のスコープを許可:
       https://www.googleapis.com/auth/calendar.readonly
       https://www.googleapis.com/auth/admin.directory.user.readonly
  3. 各ユーザーになりすまして Calendar を読む。ユーザー列挙は管理者になりすまして
     Directory API を叩く。

google-api-python-client 未インストール環境でも import 自体は失敗しないよう、
実行時に遅延 import する。
"""

from __future__ import annotations

from typing import Iterator

CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.readonly"
DIRECTORY_SCOPE = "https://www.googleapis.com/auth/admin.directory.user.readonly"


def _delegated_credentials(service_account_file: str, subject: str, scopes: list[str]):
    from google.oauth2 import service_account

    creds = service_account.Credentials.from_service_account_file(
        service_account_file, scopes=scopes
    )
    return creds.with_subject(subject)


def build_calendar_service(service_account_file: str, user_email: str):
    """指定ユーザーになりすました Calendar API サービスを返す。"""
    from googleapiclient.discovery import build

    creds = _delegated_credentials(service_account_file, user_email, [CALENDAR_SCOPE])
    return build("calendar", "v3", credentials=creds, cache_discovery=False)


def build_directory_service(service_account_file: str, admin_email: str):
    """管理者になりすました Admin SDK Directory サービスを返す。"""
    from googleapiclient.discovery import build

    creds = _delegated_credentials(service_account_file, admin_email, [DIRECTORY_SCOPE])
    return build("admin", "directory_v1", credentials=creds, cache_discovery=False)


def list_domain_users(directory_service, domain: str | None = None) -> Iterator[str]:
    """組織の全ユーザーのメールアドレスを列挙する。"""
    page_token = None
    while True:
        params = {
            "maxResults": 500,
            "orderBy": "email",
            "pageToken": page_token,
            "query": "isSuspended=false",
        }
        if domain:
            params["domain"] = domain
        else:
            params["customer"] = "my_customer"
        resp = directory_service.users().list(**params).execute()
        for user in resp.get("users", []):
            email = user.get("primaryEmail")
            if email:
                yield email
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
