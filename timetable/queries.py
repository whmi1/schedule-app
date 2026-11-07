"""Выборки для экранов интерфейса: занятия за период, исключения, тип недели."""

import datetime as dt

from .models import AcademicYear, DayOverride, Semester
from .services import Occurrence, build_occurrences


def monday_of(day: dt.date) -> dt.date:
    return day - dt.timedelta(days=day.weekday())


def semester_for(day: dt.date) -> Semester | None:
    return (
        Semester.objects.select_related("academic_year")
        .filter(start_date__lte=day, end_date__gte=day)
        .first()
    )


def occurrences_between(
    start: dt.date, end: dt.date, include_cancelled: bool = False
) -> list[Occurrence]:
    """Занятия всех семестров, пересекающихся с периодом [start, end]."""
    result: list[Occurrence] = []
    semesters = Semester.objects.filter(start_date__lte=end, end_date__gte=start).select_related(
        "academic_year"
    )
    for semester in semesters:
        result.extend(build_occurrences(semester, start, end,
                      include_cancelled=include_cancelled))
    result.sort(key=lambda o: (
        o.date, o.start_time, o.lesson.department.order))
    return result


def day_overrides_between(start: dt.date, end: dt.date) -> dict[dt.date, DayOverride]:
    return {o.date: o for o in DayOverride.objects.filter(date__range=(start, end))}


def week_type_for_week(monday: dt.date) -> str | None:
    """Тип недели или None, если неделя не входит ни в один учебный год."""
    sunday = monday + dt.timedelta(days=6)
    year = AcademicYear.objects.filter(
        start_date__lte=sunday, end_date__gte=monday).first()
    return year.week_type_for(monday) if year else None
