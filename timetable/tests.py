import datetime as dt

from django.test import TestCase

from .models import (
    AcademicYear,
    DayOverride,
    Department,
    Lesson,
    LessonOverride,
    Semester,
    WeekType,
    Weekday,
)
from .services import build_occurrences


def d(value: str) -> dt.date:
    return dt.date.fromisoformat(value)


class ScheduleTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.year = AcademicYear.objects.create(
            title="2026/2027", start_date=d("2026-09-01"), end_date=d("2027-06-30")
        )
        cls.semester = Semester.objects.create(
            academic_year=cls.year,
            title="Осенний семестр",
            start_date=d("2026-09-01"),
            end_date=d("2026-12-31"),
        )
        cls.dept = Department.objects.create(name="Кафедра ИТ", slug="it")

        common = dict(
            semester=cls.semester,
            department=cls.dept,
            start_time=dt.time(10, 45),
            end_time=dt.time(12, 20),
        )
        cls.tue_above = Lesson.objects.create(
            **common, weekday=Weekday.TUESDAY, week_type=WeekType.ABOVE,
            group="21-ПИ", building="3", room="215",
        )
        cls.tue_below = Lesson.objects.create(
            **common, weekday=Weekday.TUESDAY, week_type=WeekType.BELOW,
            group="22-ИТ", building="1", room="104",
        )
        cls.wed_every = Lesson.objects.create(
            **common, weekday=Weekday.WEDNESDAY, week_type=WeekType.EVERY,
            group="23-ЭК", building="2", room="310",
        )

    def occurrences_on(self, day: dt.date):
        return build_occurrences(self.semester, day, day)


class WeekTypeTests(ScheduleTestCase):
    def test_anchor_monday_is_filled_automatically(self):
        self.assertEqual(self.year.anchor_monday, d("2026-08-31"))

    def test_example_from_customer(self):
        # Неделя 26.10–01.11.2026 — над чертой, следующая — под чертой.
        self.assertEqual(self.year.week_type_for(
            d("2026-10-27")), WeekType.ABOVE)
        self.assertEqual(self.year.week_type_for(
            d("2026-11-03")), WeekType.BELOW)

    def test_alternation_survives_new_year(self):
        # В 2026 году 53 ISO-недели; чередование не должно сбиться.
        self.assertNotEqual(
            self.year.week_type_for(d("2026-12-28")),
            self.year.week_type_for(d("2027-01-04")),
        )

    def test_above_and_below_lessons_alternate(self):
        self.assertEqual([o.lesson for o in self.occurrences_on(
            d("2026-10-27"))], [self.tue_above])
        self.assertEqual([o.lesson for o in self.occurrences_on(
            d("2026-11-03"))], [self.tue_below])

    def test_every_week_lesson_count(self):
        # Среды с 02.09 по 30.12.2026 — 18 штук.
        wednesdays = [o for o in build_occurrences(
            self.semester) if o.lesson == self.wed_every]
        self.assertEqual(len(wednesdays), 18)


class OverrideTests(ScheduleTestCase):
    def test_day_cancel(self):
        DayOverride.objects.create(
            date=d("2026-11-04"), action=DayOverride.Action.CANCEL)
        self.assertEqual(self.occurrences_on(d("2026-11-04")), [])

    def test_day_move(self):
        DayOverride.objects.create(
            date=d("2026-11-11"), action=DayOverride.Action.MOVE, target_date=d("2026-11-14")
        )
        self.assertEqual(self.occurrences_on(d("2026-11-11")), [])
        moved = self.occurrences_on(d("2026-11-14"))
        self.assertEqual(len(moved), 1)
        self.assertEqual(moved[0].lesson, self.wed_every)
        self.assertEqual(moved[0].original_date, d("2026-11-11"))
        self.assertTrue(moved[0].is_changed)

    def test_lesson_cancel(self):
        LessonOverride.objects.create(
            lesson=self.tue_above, date=d("2026-10-27"), action=LessonOverride.Action.CANCEL
        )
        self.assertEqual(self.occurrences_on(d("2026-10-27")), [])

    def test_lesson_room_change(self):
        LessonOverride.objects.create(
            lesson=self.wed_every, date=d("2026-11-18"),
            action=LessonOverride.Action.CHANGE, new_room="101",
        )
        occ = self.occurrences_on(d("2026-11-18"))[0]
        self.assertEqual(occ.room, "101")
        self.assertEqual(occ.building, "2")
        self.assertTrue(occ.is_changed)

    def test_uid_is_stable_after_move(self):
        before = self.occurrences_on(d("2026-11-11"))[0].uid
        DayOverride.objects.create(
            date=d("2026-11-11"), action=DayOverride.Action.MOVE, target_date=d("2026-11-14")
        )
        after = self.occurrences_on(d("2026-11-14"))[0].uid
        self.assertEqual(before, after)

    def test_valid_to_limits_lesson(self):
        self.wed_every.valid_to = d("2026-11-30")
        self.wed_every.save()
        december = build_occurrences(
            self.semester, d("2026-12-01"), d("2026-12-31"))
        self.assertFalse(any(o.lesson == self.wed_every for o in december))
