"""
Разворачивание шаблона расписания в конкретные занятия по датам.

Порядок применения правил для каждой даты семестра (исходной даты):
1. Исключение на день «отмена» — в этот день занятий нет.
2. Исключение на день «перенос» — все занятия дня переезжают на другую дату.
3. Занятие из шаблона попадает в день, если совпадает день недели, тип недели
   («над / под чертой» или «каждую») и дата входит в период действия занятия.
4. Исключение для занятия: «отмена» убирает его, «изменение» подменяет
   дату, время, корпус или аудиторию.
5. К занятию подставляется примечание к его исходной дате, если оно есть.

С include_cancelled=True отменённые занятия тоже возвращаются, с флагом
is_cancelled — это нужно интерфейсу, чтобы показать их перечёркнутыми
и дать вернуть. Фиды календаря вызывают генератор без этого флага.

Тип недели всегда считается по исходной дате: если среду перенесли на субботу,
в субботу пройдут занятия той недели, к которой относилась среда.
"""

import datetime as dt
from collections import defaultdict
from dataclasses import dataclass

from .models import DayOverride, Lesson, LessonOverride, OccurrenceNote, Semester, WeekType


@dataclass(frozen=True)
class Occurrence:
    """Одно конкретное занятие в конкретный день."""

    lesson: Lesson
    original_date: dt.date
    date: dt.date
    start_time: dt.time
    end_time: dt.time
    building: str
    room: str
    is_changed: bool
    note: str = ""
    is_cancelled: bool = False
    reason: str = ""

    @property
    def uid(self) -> str:
        # Привязан к исходной дате, поэтому при переносе событие в календаре
        # обновляется, а не дублируется.
        return f"lesson-{self.lesson.pk}-{self.original_date:%Y%m%d}@schedule-app"


def daterange(start: dt.date, end: dt.date):
    day = start
    while day <= end:
        yield day
        day += dt.timedelta(days=1)


def lesson_occurs_on(lesson: Lesson, day: dt.date, week_type: str) -> bool:
    if day.weekday() != lesson.weekday:
        return False
    if lesson.valid_from and day < lesson.valid_from:
        return False
    if lesson.valid_to and day > lesson.valid_to:
        return False
    return lesson.week_type in (WeekType.EVERY, week_type)


def build_occurrences(
    semester: Semester,
    start: dt.date | None = None,
    end: dt.date | None = None,
    include_cancelled: bool = False,
) -> list[Occurrence]:
    """Все занятия семестра, итоговая дата которых попадает в [start, end]."""
    start = start or semester.start_date
    end = end or semester.end_date
    year = semester.academic_year

    lessons_by_weekday: dict[int, list[Lesson]] = defaultdict(list)
    for lesson in semester.lessons.select_related("department"):
        lessons_by_weekday[lesson.weekday].append(lesson)

    day_overrides = {
        o.date: o
        for o in DayOverride.objects.filter(date__range=(semester.start_date, semester.end_date))
    }
    lesson_overrides = {
        (o.lesson_id, o.date): o
        for o in LessonOverride.objects.filter(lesson__semester=semester)
    }
    notes = {
        (n.lesson_id, n.date): n.text
        for n in OccurrenceNote.objects.filter(lesson__semester=semester)
    }

    result: list[Occurrence] = []

    # Перебираем весь семестр, а не только [start, end]: занятие могли перенести
    # в запрошенный период с даты, которая лежит за его пределами.
    for source_day in daterange(semester.start_date, semester.end_date):
        day_override = day_overrides.get(source_day)
        day_cancelled = bool(
            day_override and day_override.action == DayOverride.Action.CANCEL)
        if day_cancelled and not include_cancelled:
            continue

        day_moved = bool(day_override and day_override.action ==
                         DayOverride.Action.MOVE)
        target_day = day_override.target_date if day_moved else source_day
        week_type = year.week_type_for(source_day)

        for lesson in lessons_by_weekday.get(source_day.weekday(), []):
            if not lesson_occurs_on(lesson, source_day, week_type):
                continue

            override = lesson_overrides.get((lesson.pk, source_day))
            lesson_cancelled = bool(
                override and override.action == LessonOverride.Action.CANCEL)
            is_cancelled = day_cancelled or lesson_cancelled
            if is_cancelled and not include_cancelled:
                continue

            occ_date = target_day
            start_time, end_time = lesson.start_time, lesson.end_time
            building, room = lesson.building, lesson.room
            is_changed = day_moved
            reason = day_override.reason if day_override else ""

            if override:
                reason = override.reason or reason
                if override.action == LessonOverride.Action.CHANGE:
                    occ_date = override.new_date or occ_date
                    start_time = override.new_start_time or start_time
                    end_time = override.new_end_time or end_time
                    building = override.new_building or building
                    room = override.new_room or room
                    is_changed = True

            if start <= occ_date <= end:
                result.append(
                    Occurrence(
                        lesson=lesson,
                        original_date=source_day,
                        date=occ_date,
                        start_time=start_time,
                        end_time=end_time,
                        building=building,
                        room=room,
                        is_changed=is_changed,
                        note=notes.get((lesson.pk, source_day), ""),
                        is_cancelled=is_cancelled,
                        reason=reason,
                    )
                )

    result.sort(key=lambda o: (
        o.date, o.start_time, o.lesson.department.order))
    return result
