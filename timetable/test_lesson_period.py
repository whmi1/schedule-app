from django.contrib.auth import get_user_model

from .models import Lesson
from .services import build_occurrences
from .tests import ScheduleTestCase, d


class LessonPeriodTests(ScheduleTestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            "teacher", password="secret-pass-123")
        self.client.force_login(user)
        self.url = f"/semesters/{self.semester.pk}/lessons/add/"

    def form_data(self, **overrides):
        data = {
            "department": self.dept.pk,
            "weekday": 3,  # четверг
            "start_time": "09:00",
            "end_time": "10:35",
            "week_type": "every",
            "valid_from": "",
            "valid_to": "",
            "group": "24-МТ",
            "building": "4",
            "room": "401",
            "lesson_type": "",
            "note": "",
        }
        data.update(overrides)
        return data

    def test_lesson_added_mid_semester(self):
        response = self.client.post(
            self.url, self.form_data(valid_from="2026-11-05"))
        self.assertEqual(response.status_code, 302)
        lesson = Lesson.objects.get(group="24-МТ")
        dates = [o.date for o in build_occurrences(
            self.semester) if o.lesson == lesson]
        # Четверги с 05.11 по 31.12.2026.
        self.assertEqual(len(dates), 9)
        self.assertEqual(dates[0], d("2026-11-05"))

    def test_rejects_date_outside_semester(self):
        response = self.client.post(
            self.url, self.form_data(valid_to="2027-02-01"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Дата должна быть в пределах семестра")
        self.assertFalse(Lesson.objects.filter(group="24-МТ").exists())

    def test_rejects_period_end_before_start(self):
        response = self.client.post(
            self.url, self.form_data(
                valid_from="2026-11-20", valid_to="2026-11-10")
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response, "Дата окончания не может быть раньше даты начала.")
