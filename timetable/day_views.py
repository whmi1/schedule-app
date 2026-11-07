import datetime as dt

from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import render
from django.utils import timezone

from .day_layout import hour_range, layout_day, minutes_of
from .models import DayOverride, Department, WeekType
from .queries import monday_of, occurrences_between, week_type_for_week

WEEKDAY_SHORT = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
PALETTE_SIZE = 5


@login_required
def day_view(request, day: str | None = None):
    today = timezone.localdate()
    if day:
        try:
            target = dt.date.fromisoformat(day)
        except ValueError:
            raise Http404
    else:
        target = today

    monday = monday_of(target)
    week_occurrences = occurrences_between(
        monday, monday + dt.timedelta(days=6), include_cancelled=True)
    dates_with_lessons = {
        o.date for o in week_occurrences if not o.is_cancelled}

    week_days = [
        {
            "date": monday + dt.timedelta(days=i),
            "short": WEEKDAY_SHORT[i],
            "is_selected": monday + dt.timedelta(days=i) == target,
            "is_today": monday + dt.timedelta(days=i) == today,
            "has_lessons": monday + dt.timedelta(days=i) in dates_with_lessons,
        }
        for i in range(7)
    ]

    day_occurrences = [o for o in week_occurrences if o.date == target]
    start_hour, end_hour = hour_range(day_occurrences)
    blocks = layout_day(day_occurrences, start_hour)

    # Цвет блока — по кафедре: порядковый номер кафедры по кругу палитры.
    color_by_department = {
        pk: index % PALETTE_SIZE
        for index, pk in enumerate(Department.objects.values_list("pk", flat=True))
    }
    for block in blocks:
        block.color = color_by_department.get(
            block.occ.lesson.department_id, 0)

    hours = [{"label": f"{h}:00", "offset": (
        h - start_hour) * 60} for h in range(start_hour, end_hour + 1)]

    now_offset = None
    if target == today:
        now = timezone.localtime().time()
        offset = minutes_of(now) - start_hour * 60
        if 0 <= offset <= (end_hour - start_hour) * 60:
            now_offset = offset

    week_type = week_type_for_week(monday)

    return render(
        request,
        "timetable/day.html",
        {
            "date": target,
            "monday": monday,
            "week_days": week_days,
            "blocks": blocks,
            "hours": hours,
            "total_minutes": (end_hour - start_hour) * 60,
            "now_offset": now_offset,
            "day_override": DayOverride.objects.filter(date=target).first(),
            "week_type": week_type,
            "week_type_label": WeekType(week_type).label if week_type else None,
            "prev_day": target - dt.timedelta(days=1),
            "next_day": target + dt.timedelta(days=1),
            "prev_week_day": target - dt.timedelta(days=7),
            "next_week_day": target + dt.timedelta(days=7),
            "is_today": target == today,
        },
    )
