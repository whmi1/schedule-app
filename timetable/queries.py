"""Выборки для экранов интерфейса: занятия за период и тип недели."""

import datetime as dt

from .models import AcademicYear, Semester
from .services import Occurrence, build_occurrences


def monday_of(day: dt.date) -> dt.date:
    return day - dt.timedelta(days=day.weekday())


def occurrences_between(start: dt.date, end: dt.date) -> list[Occurrence]:
    """Занятия всех семестров, пересекающихся с периодом [start, end]."""
    result: list[Occurrence] = []
    semesters = Semester.objects.filter(start_date__lte=end, end_date__gte=start).select_related(
        "academic_year"
    )
    for semester in semesters:
        result.extend(build_occurrences(semester, start, end))
    result.sort(key=lambda o: (
        o.date, o.start_time, o.lesson.department.order))
    return result


def week_type_for_week(monday: dt.date) -> str | None:
    """Тип недели или None, если неделя не входит ни в один учебный год."""
    sunday = monday + dt.timedelta(days=6)
    year = AcademicYear.objects.filter(
        start_date__lte=sunday, end_date__gte=monday).first()
    return year.week_type_for(monday) if year else None
