from django.contrib.auth import get_user_model
from icalendar import Calendar

from .ics import build_daily_calendar, build_department_calendar
from .models import OccurrenceNote
from .services import build_occurrences
from .tests import ScheduleTestCase, d


class OccurrenceNoteTests(ScheduleTestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            "teacher", password="secret-pass-123")
        self.client.force_login(user)
        self.url = f"/occurrence/{self.tue_above.pk}/2026-10-27/"

    def test_save_note(self):
        response = self.client.post(
            self.url, {"text": "Принести контрольные", "next": "/week/2026-10-27/"})
        self.assertRedirects(response, "/week/2026-10-27/",
                             fetch_redirect_response=False)
        occ = next(o for o in build_occurrences(
            self.semester, d("2026-10-27"), d("2026-10-27")))
        self.assertEqual(occ.note, "Принести контрольные")

    def test_empty_text_deletes_note(self):
        OccurrenceNote.objects.create(
            lesson=self.tue_above, date=d("2026-10-27"), text="Старое")
        self.client.post(self.url, {"text": "   "})
        self.assertFalse(OccurrenceNote.objects.exists())

    def test_note_shown_in_week_view(self):
        OccurrenceNote.objects.create(lesson=self.tue_above, date=d(
            "2026-10-27"), text="Принести контрольные")
        response = self.client.get("/week/2026-10-27/")
        self.assertContains(response, "Принести контрольные")

    def test_note_in_feeds(self):
        OccurrenceNote.objects.create(lesson=self.tue_above, date=d(
            "2026-10-27"), text="Принести контрольные")

        daily = Calendar.from_ical(
            build_daily_calendar(today=d("2026-09-01")).to_ical())
        event = next(e for e in daily.walk("VEVENT") if str(
            e["uid"]) == "daily-20261027@schedule-app")
        self.assertIn("Принести контрольные", str(event["description"]))

        dept = Calendar.from_ical(build_department_calendar(
            self.dept, today=d("2026-09-01")).to_ical())
        event = next(e for e in dept.walk("VEVENT") if str(
            e["uid"]).endswith("20261027@schedule-app"))
        self.assertIn("Принести контрольные", str(event["description"]))

    def test_partial_returns_fragment(self):
        response = self.client.get(self.url + "?partial=1")
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "<html")
        self.assertContains(response, "21-ПИ")

    def test_foreign_next_is_ignored(self):
        response = self.client.post(
            self.url, {"text": "x", "next": "https://evil.example/"})
        self.assertRedirects(response, "/day/2026-10-27/",
                             fetch_redirect_response=False)

    def test_wrong_date_returns_404(self):
        # 28.10.2026 — среда, а занятие по вторникам.
        self.assertEqual(self.client.get(
            f"/occurrence/{self.tue_above.pk}/2026-10-28/").status_code, 404)
