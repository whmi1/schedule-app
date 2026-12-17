import datetime as dt

from django.test import TestCase
from icalendar import Calendar

from .ics import build_daily_calendar
from .models import AppSettings, Faculty, Lesson, WeekType, Weekday
from .tests import ScheduleTestCase, d


def events(cal) -> list:
    parsed = Calendar.from_ical(cal.to_ical())
    return list(parsed.walk("VEVENT"))


class DailyFeedTests(ScheduleTestCase):
    def daily_and_week(self, cal):
        evs = events(cal)
        daily = [e for e in evs if str(e["uid"]).startswith("daily-")]
        week = [e for e in evs if str(e["uid"]).startswith("week-")]
        return daily, week

    def test_counts(self):
        daily, week = self.daily_and_week(
            build_daily_calendar(today=d("2026-09-01")))
        # каждый вторник и каждую среду есть занятия
        self.assertEqual(len(daily), 36)
        self.assertEqual(len(week), 18)   # понедельники с 31.08 по 28.12.2026

    def test_all_timed_lessons_are_in_the_same_calendar(self):
        cal = Calendar.from_ical(build_daily_calendar(
            today=d("2026-09-01")).to_ical())
        timed = [e for e in events(cal) if isinstance(e.decoded("dtstart"), dt.datetime)]
        self.assertEqual(len(timed), 36)
        event = next(e for e in timed if str(e["uid"]).endswith("20261027@schedule-app"))
        self.assertEqual(str(event["summary"]), "21-ПИ")
        self.assertIn("Факультет: Факультет ИТ", str(event["description"]))
        self.assertEqual(event.decoded("dtstart"), dt.datetime(
            2026, 10, 27, 7, 45, tzinfo=dt.timezone.utc))

    def test_calendar_includes_lessons_from_multiple_faculties(self):
        other_faculty = Faculty.objects.create(
            name="Факультет экономики", slug="economics", order=1)
        Lesson.objects.create(
            semester=self.semester,
            faculty=other_faculty,
            weekday=Weekday.THURSDAY,
            start_time=dt.time(13, 0),
            end_time=dt.time(14, 30),
            week_type=WeekType.EVERY,
            group="ЭК-11",
            building="4",
            room="401",
        )
        cal = Calendar.from_ical(build_daily_calendar(
            today=d("2026-09-01")).to_ical())
        event = next(e for e in events(cal) if str(e["uid"]).startswith("lesson-")
                     and str(e["summary"]) == "ЭК-11")
        self.assertIn("Факультет: Факультет экономики", str(event["description"]))

    def test_week_type_title(self):
        _, week = self.daily_and_week(
            build_daily_calendar(today=d("2026-09-01")))
        titles = {e.decoded("dtstart"): str(e["summary"]) for e in week}
        self.assertEqual(titles[d("2026-10-26")], "Неделя над чертой")
        self.assertEqual(titles[d("2026-11-02")], "Неделя под чертой")

    def test_daily_alarm_at_six(self):
        daily, _ = self.daily_and_week(
            build_daily_calendar(today=d("2026-09-01")))
        alarm = daily[0].walk("VALARM")[0]
        self.assertEqual(alarm.decoded("trigger"), dt.timedelta(hours=6))

    def test_daily_alarm_can_be_disabled(self):
        app = AppSettings.load()
        app.daily_enabled = False
        app.save()
        daily, week = self.daily_and_week(
            build_daily_calendar(today=d("2026-09-01")))
        self.assertTrue(all(not e.walk("VALARM") for e in daily))
        self.assertTrue(all(e.walk("VALARM") for e in week))


class FeedViewTests(TestCase):
    def test_wrong_token_returns_404(self):
        AppSettings.load()
        self.assertEqual(self.client.get(
            "/feed/wrong-token/daily.ics").status_code, 404)

    def test_correct_token_returns_calendar(self):
        token = AppSettings.load().feed_token
        response = self.client.get(f"/feed/{token}/daily.ics")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("text/calendar"))
