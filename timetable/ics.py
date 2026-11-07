"""
Сборка ICS-календарей для подписки.

Календарь кафедры содержит только занятия этой кафедры, без напоминаний.
Служебный календарь «Расписание» содержит:
- событие на весь день «Расписание на сегодня» на каждый учебный день,
  в описании — все занятия дня по всем кафедрам вместе с примечаниями;
- событие на весь день «Неделя над/под чертой» на каждый понедельник семестра.
Напоминания добавляются только в служебный календарь и только если они
включены в настройках.
"""

import datetime as dt
from collections import defaultdict
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone
from icalendar import Alarm, Calendar, Event

from .models import AppSettings, Department, Semester, WeekType
from .services import Occurrence, build_occurrences

PRODID = "-//schedule-app//RU"
HISTORY_DAYS = 30
LOCAL_TZ = ZoneInfo(settings.TIME_ZONE)


def _new_calendar(name: str) -> Calendar:
    cal = Calendar()
    cal.add("prodid", PRODID)
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")
    cal.add("x-wr-calname", name)
    cal.add("x-wr-timezone", settings.TIME_ZONE)
    cal.add("refresh-interval", dt.timedelta(hours=1),
            parameters={"VALUE": "DURATION"})
    cal.add("x-published-ttl", "PT1H")
    return cal


def _to_utc(day: dt.date, t: dt.time) -> dt.datetime:
    return dt.datetime.combine(day, t, tzinfo=LOCAL_TZ).astimezone(dt.timezone.utc)


def _window_start(today: dt.date) -> dt.date:
    return today - dt.timedelta(days=HISTORY_DAYS)


def _active_semesters(today: dt.date):
    return Semester.objects.filter(end_date__gte=_window_start(today)).select_related("academic_year")


def _active_occurrences(today: dt.date) -> list[Occurrence]:
    window_start = _window_start(today)
    result: list[Occurrence] = []
    for semester in _active_semesters(today):
        result.extend(build_occurrences(
            semester, start=max(window_start, semester.start_date)))
    result.sort(key=lambda o: (
        o.date, o.start_time, o.lesson.department.order))
    return result


def _alarm(at: dt.time, text: str) -> Alarm:
    # У события на весь день начало — полночь, поэтому смещение от начала
    # равно времени срабатывания: 6:00 → PT6H.
    alarm = Alarm()
    alarm.add("action", "DISPLAY")
    alarm.add("description", text)
    alarm.add("trigger", dt.timedelta(hours=at.hour, minutes=at.minute))
    return alarm


def _all_day_event(uid: str, day: dt.date, summary: str, stamp: dt.datetime) -> Event:
    event = Event()
    event.add("uid", uid)
    event.add("dtstamp", stamp)
    event.add("dtstart", day)
    event.add("dtend", day + dt.timedelta(days=1))
    event.add("summary", summary)
    event.add("transp", "TRANSPARENT")  # не помечать день как «занят»
    return event


def _lesson_notes(occ: Occurrence) -> list[str]:
    notes = []
    if occ.note:
        notes.append(f"Примечание: {occ.note}")
    if occ.date != occ.original_date:
        notes.append(f"Перенесено с {occ.original_date:%d.%m.%Y}")
    elif occ.is_changed:
        notes.append("Изменено относительно основного расписания")
    if occ.lesson.note:
        notes.append(occ.lesson.note)
    return notes


def _lesson_event(occ: Occurrence, stamp: dt.datetime) -> Event:
    lesson = occ.lesson
    summary = lesson.group
    if lesson.lesson_type:
        summary += f" · {lesson.lesson_type}"

    event = Event()
    event.add("uid", occ.uid)
    event.add("dtstamp", stamp)
    event.add("dtstart", _to_utc(occ.date, occ.start_time))
    event.add("dtend", _to_utc(occ.date, occ.end_time))
    event.add("summary", summary)
    event.add("location", f"Корпус {occ.building}, ауд. {occ.room}")
    notes = _lesson_notes(occ)
    if notes:
        event.add("description", "\n".join(notes))
    return event


def _daily_line(occ: Occurrence) -> str:
    line = (
        f"{occ.start_time:%H:%M}–{occ.end_time:%H:%M} {occ.lesson.group}, "
        f"корп. {occ.building}, ауд. {occ.room} — {occ.lesson.department.name}"
    )
    if occ.date != occ.original_date:
        line += f" (перенос с {occ.original_date:%d.%m})"
    elif occ.is_changed:
        line += " (изменено)"
    if occ.note:
        line += f"\n    ✎ {occ.note}"
    return line


def build_department_calendar(department: Department, today: dt.date | None = None) -> Calendar:
    today = today or timezone.localdate()
    stamp = timezone.now()
    cal = _new_calendar(department.name)
    for occ in _active_occurrences(today):
        if occ.lesson.department_id == department.pk:
            cal.add_component(_lesson_event(occ, stamp))
    return cal


def build_daily_calendar(today: dt.date | None = None) -> Calendar:
    today = today or timezone.localdate()
    stamp = timezone.now()
    app = AppSettings.load()
    cal = _new_calendar("Расписание")

    by_day: dict[dt.date, list[Occurrence]] = defaultdict(list)
    for occ in _active_occurrences(today):
        by_day[occ.date].append(occ)

    for day, items in sorted(by_day.items()):
        event = _all_day_event(
            f"daily-{day:%Y%m%d}@schedule-app", day, "Расписание на сегодня", stamp)
        event.add("description", "\n".join(_daily_line(o) for o in items))
        if app.daily_enabled:
            event.add_component(
                _alarm(app.daily_time, "Расписание на сегодня"))
        cal.add_component(event)

    window_start = _window_start(today)
    mondays: dict[dt.date, object] = {}
    for semester in _active_semesters(today):
        # Начинаем с понедельника недели, в которую входит начало семестра,
        # чтобы первая неделя тоже получила уведомление.
        monday = semester.start_date - \
            dt.timedelta(days=semester.start_date.weekday())
        while monday <= semester.end_date:
            if monday >= window_start:
                mondays.setdefault(monday, semester.academic_year)
            monday += dt.timedelta(days=7)

    for monday, year in sorted(mondays.items()):
        label = WeekType(year.week_type_for(monday)).label.lower()
        event = _all_day_event(
            f"week-{monday:%Y%m%d}@schedule-app", monday, f"Неделя {label}", stamp)
        if app.week_enabled:
            event.add_component(_alarm(app.week_time, f"Неделя {label}"))
        cal.add_component(event)

    return cal
