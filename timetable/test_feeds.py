import datetime as dt

from django.test import TestCase
from icalendar import Calendar

from .ics import build_daily_calendar, build_department_calendar
from .models import AppSettings
from .tests import ScheduleTestCase, d


def events(cal) -> list:
    parsed = Calendar.from_ical(cal.to_ical())
    return list(parsed.walk("VEVENT"))


class DepartmentFeedTests(ScheduleTestCase):
    def test_all_lessons_present(self):
        # 18 вторников (над/под чертой чередуются) + 18 сред.
        cal = build_department_calendar(self.dept, today=d("2026-09-01"))
        self.assertEqual(len(events(cal)), 36)

    def test_time_is_converted_to_utc(self):
        cal = build_department_calendar(self.dept, today=d("2026-09-01"))
        ev = next(e for e in events(cal) if str(
            e["uid"]).endswith("20261027@schedule-app"))
        self.assertEqual(
            ev.decoded("dtstart"), dt.datetime(
                2026, 10, 27, 7, 45, tzinfo=dt.timezone.utc)
        )
        self.assertEqual(str(ev["summary"]), "21-ПИ")
        self.assertEqual(str(ev["location"]), "Корпус 3, ауд. 215")

    def test_no_alarms_in_department_feed(self):
        cal = build_department_calendar(self.dept, today=d("2026-09-01"))
        self.assertEqual(list(Calendar.from_ical(
            cal.to_ical()).walk("VALARM")), [])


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
