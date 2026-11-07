from django.contrib.auth import get_user_model
from icalendar import Calendar

from .ics import build_daily_calendar
from .models import DayOverride, LessonOverride
from .services import build_occurrences
from .tests import ScheduleTestCase, d


class LoggedInCase(ScheduleTestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            "teacher", password="secret-pass-123")
        self.client.force_login(user)


class OccurrenceExceptionTests(LoggedInCase):
    def setUp(self):
        super().setUp()
        self.base = f"/occurrence/{self.tue_above.pk}/2026-10-27/"
        self.day = d("2026-10-27")

    def change_data(self, **overrides):
        data = {
            "new_date": "",
            "new_start_time": "",
            "new_end_time": "",
            "new_building": "",
            "new_room": "",
            "reason": "",
        }
        data.update(overrides)
        return data

    def test_cancel_and_restore(self):
        response = self.client.post(
            self.base + "cancel/", {"reason": "Болезнь", "next": "/week/2026-10-27/"})
        self.assertRedirects(response, "/week/2026-10-27/",
                             fetch_redirect_response=False)

        self.assertEqual(build_occurrences(
            self.semester, self.day, self.day), [])
        cancelled = build_occurrences(
            self.semester, self.day, self.day, include_cancelled=True)
        self.assertEqual(len(cancelled), 1)
        self.assertTrue(cancelled[0].is_cancelled)
        self.assertEqual(cancelled[0].reason, "Болезнь")

        self.assertContains(self.client.get(
            "/week/2026-10-27/"), "Отменено: Болезнь")
        self.assertEqual(self.client.get(self.base).status_code, 200)

        self.client.post(self.base + "restore/")
        self.assertFalse(LessonOverride.objects.exists())
        self.assertEqual(len(build_occurrences(
            self.semester, self.day, self.day)), 1)

    def test_change_room(self):
        response = self.client.post(
            self.base + "change/", self.change_data(new_room="101"))
        self.assertEqual(response.status_code, 302)
        occ = build_occurrences(self.semester, self.day, self.day)[0]
        self.assertEqual(occ.room, "101")
        self.assertTrue(occ.is_changed)

    def test_change_requires_some_value(self):
        response = self.client.post(self.base + "change/", self.change_data())
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response, "Для изменения укажите хотя бы одно новое значение.")

    def test_change_date_outside_semester(self):
        response = self.client.post(
            self.base + "change/", self.change_data(new_date="2027-01-20"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Дата должна быть в пределах семестра")

    def test_move_to_other_date(self):
        self.client.post(self.base + "change/",
                         self.change_data(new_date="2026-10-29"))
        moved = build_occurrences(
            self.semester, d("2026-10-29"), d("2026-10-29"))
        self.assertEqual(len(moved), 1)
        self.assertEqual(moved[0].original_date, self.day)


class DayExceptionTests(LoggedInCase):
    url = "/day-override/2026-11-04/"

    def test_cancel_day(self):
        response = self.client.post(
            self.url, {"action": "cancel",
                       "target_date": "2026-11-05", "reason": "Праздник"}
        )
        self.assertEqual(response.status_code, 302)
        override = DayOverride.objects.get(date=d("2026-11-04"))
        self.assertIsNone(override.target_date)

        self.assertEqual(build_occurrences(
            self.semester, d("2026-11-04"), d("2026-11-04")), [])
        self.assertContains(self.client.get(
            "/week/2026-11-04/"), "День отменён — Праздник")

        daily = Calendar.from_ical(
            build_daily_calendar(today=d("2026-09-01")).to_ical())
        uids = {str(e["uid"]) for e in daily.walk("VEVENT")}
        self.assertNotIn("daily-20261104@schedule-app", uids)

    def test_move_day(self):
        self.client.post(
            self.url, {"action": "move", "target_date": "2026-11-07", "reason": ""})
        moved = build_occurrences(
            self.semester, d("2026-11-07"), d("2026-11-07"))
        self.assertEqual([o.lesson for o in moved], [self.wed_every])

    def test_move_day_outside_semester(self):
        response = self.client.post(
            self.url, {"action": "move", "target_date": "2027-02-01", "reason": ""})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Дата должна быть в пределах семестра")

    def test_date_outside_any_semester(self):
        response = self.client.post(
            "/day-override/2027-03-01/", {"action": "cancel", "reason": ""})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Эта дата не входит ни в один семестр.")

    def test_delete_day_override(self):
        DayOverride.objects.create(
            date=d("2026-11-04"), action=DayOverride.Action.CANCEL)
        self.client.post(self.url + "delete/")
        self.assertFalse(DayOverride.objects.exists())
