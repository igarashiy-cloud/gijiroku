"""カレンダーから予定を取得し、社外アポを抽出する。"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

from . import google_client
from .classifier import Classification, ClassificationConfig, classify


@dataclass
class Appointment:
    """抽出した社外アポ 1 件。"""

    owner: str  # カレンダー所有者(社内メンバー)のメール
    title: str
    start: str  # ISO8601 or 日付(終日)
    end: str
    location: str
    confidence: str
    reasons: list[str]
    external_domains: list[str] = field(default_factory=list)
    attendees: list[str] = field(default_factory=list)
    html_link: str = ""
    event_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _event_time(node: dict[str, Any]) -> str:
    return node.get("dateTime") or node.get("date") or ""


def _iter_events(service, calendar_id: str, time_min: str, time_max: str) -> Iterable[dict]:
    page_token = None
    while True:
        resp = (
            service.events()
            .list(
                calendarId=calendar_id,
                timeMin=time_min,
                timeMax=time_max,
                singleEvents=True,
                orderBy="startTime",
                maxResults=250,
                pageToken=page_token,
            )
            .execute()
        )
        for event in resp.get("items", []):
            yield event
        page_token = resp.get("nextPageToken")
        if not page_token:
            break


def extract_from_event(
    owner: str, event: dict[str, Any], cfg: ClassificationConfig
) -> Appointment | None:
    """1 件のイベントを判定し、社外アポなら Appointment を返す。"""
    title = event.get("summary") or ""
    attendees = [
        a.get("email", "")
        for a in event.get("attendees", [])
        if a.get("email") and not a.get("resource")
    ]
    organizer = (event.get("organizer") or {}).get("email")

    result: Classification = classify(
        title,
        attendee_emails=attendees,
        organizer_email=organizer,
        config=cfg,
    )
    if not result.is_external:
        return None

    # reasons から社外ドメインを抜き出して保持（表示用）。
    external_domains: list[str] = []
    for domain in _external_domains(attendees, organizer, cfg):
        external_domains.append(domain)

    return Appointment(
        owner=owner,
        title=title,
        start=_event_time(event.get("start", {})),
        end=_event_time(event.get("end", {})),
        location=event.get("location", "") or "",
        confidence=result.confidence,
        reasons=list(result.reasons),
        external_domains=external_domains,
        attendees=attendees,
        html_link=event.get("htmlLink", "") or "",
        event_id=event.get("id", "") or "",
    )


def _external_domains(
    attendees: list[str], organizer: str | None, cfg: ClassificationConfig
) -> list[str]:
    from .classifier import _email_domain, _is_external_domain

    domains: list[str] = []
    if not cfg.company_domains:
        return domains
    for email in list(attendees) + ([organizer] if organizer else []):
        domain = _email_domain(email)
        if _is_external_domain(domain, cfg.company_domains):
            domains.append(domain)
    return sorted(set(domains))


def time_window(days_back: int, days_forward: int, now: datetime | None = None) -> tuple[str, str]:
    now = now or datetime.now(timezone.utc)
    time_min = (now - timedelta(days=days_back)).isoformat()
    time_max = (now + timedelta(days=days_forward)).isoformat()
    return time_min, time_max


def fetch_for_user(
    service_account_file: str,
    user_email: str,
    time_min: str,
    time_max: str,
    cfg: ClassificationConfig,
) -> list[Appointment]:
    """1 ユーザーのカレンダーから社外アポを抽出する。"""
    service = google_client.build_calendar_service(service_account_file, user_email)
    results: list[Appointment] = []
    for event in _iter_events(service, user_email, time_min, time_max):
        appt = extract_from_event(user_email, event, cfg)
        if appt is not None:
            results.append(appt)
    return results
