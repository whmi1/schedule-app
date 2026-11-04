import secrets

from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404

from .ics import build_daily_calendar, build_department_calendar
from .models import AppSettings, Department


def _check_token(token: str) -> None:
    expected = AppSettings.load().feed_token
    # compare_digest сравнивает за постоянное время, чтобы токен нельзя было
    # подобрать по разнице во времени ответа.
    if not secrets.compare_digest(token.encode(), expected.encode()):
        raise Http404


def _ics_response(calendar, filename: str) -> HttpResponse:
    response = HttpResponse(
        calendar.to_ical(), content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = f'inline; filename="{filename}"'
    response["Cache-Control"] = "no-cache"
    return response


def department_feed(request, token: str, slug: str):
    _check_token(token)
    department = get_object_or_404(Department, slug=slug)
    return _ics_response(build_department_calendar(department), f"{slug}.ics")


def daily_feed(request, token: str):
    _check_token(token)
    return _ics_response(build_daily_calendar(), "daily.ics")
