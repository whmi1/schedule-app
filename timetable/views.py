import datetime as dt
import secrets
from collections import defaultdict

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from .ics import build_daily_calendar, build_department_calendar
from .models import AppSettings, Department, WeekType
from .queries import day_overrides_between, monday_of, occurrences_between, week_type_for_week


# ---------- ICS-фиды ----------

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


# ---------- Интерфейс ----------

@login_required
def week_view(request, day: str | None = None):
    today = timezone.localdate()
    if day:
        try:
            target = dt.date.fromisoformat(day)
        except ValueError:
            raise Http404
    else:
        target = today

    monday = monday_of(target)
    sunday = monday + dt.timedelta(days=6)

    by_date = defaultdict(list)
    for occ in occurrences_between(monday, sunday, include_cancelled=True):
        by_date[occ.date].append(occ)
    overrides = day_overrides_between(monday, sunday)

    days = []
    for offset in range(7):
        date = monday + dt.timedelta(days=offset)
        items = by_date.get(date, [])
        override = overrides.get(date)
        # Воскресенье показываем, только если на него что-то перенесли.
        if offset == 6 and not items and not override:
            continue
        days.append(
            {"date": date, "occurrences": items,
                "override": override, "is_today": date == today}
        )

    week_type = week_type_for_week(monday)

    return render(
        request,
        "timetable/week.html",
        {
            "monday": monday,
            "sunday": sunday,
            "days": days,
            "week_type": week_type,
            "week_type_label": WeekType(week_type).label if week_type else None,
            "prev_monday": monday - dt.timedelta(days=7),
            "next_monday": monday + dt.timedelta(days=7),
            "is_current_week": monday == monday_of(today),
        },
    )
