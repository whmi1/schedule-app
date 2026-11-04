from django.contrib.auth import get_user_model

from .models import Lesson
from .tests import ScheduleTestCase


class LessonViewsTests(ScheduleTestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            "teacher", password="secret-pass-123")
        self.client.force_login(user)

    def form_data(self, **overrides):
        data = {
            "department": self.dept.pk,
            "weekday": 3,
            "start_time": "09:00",
            "end_time": "10:35",
            "week_type": "every",
            "group": "24-МТ",
            "building": "4",
            "room": "401",
            "lesson_type": "",
            "note": "",
        }
        data.update(overrides)
        return data

    def test_list_shows_lessons(self):
        response = self.client.get(f"/semesters/{self.semester.pk}/lessons/")
        self.assertContains(response, "21-ПИ")
        self.assertContains(response, "22-ИТ")

    def test_create(self):
        response = self.client.post(
            f"/semesters/{self.semester.pk}/lessons/add/", self.form_data())
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Lesson.objects.filter(
            semester=self.semester, group="24-МТ").exists())

    def test_create_rejects_end_before_start(self):
        before = Lesson.objects.count()
        response = self.client.post(
            f"/semesters/{self.semester.pk}/lessons/add/", self.form_data(
                end_time="08:00")
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response, "Конец занятия должен быть позже начала.")
        self.assertEqual(Lesson.objects.count(), before)

    def test_copy_prefills_form(self):
        response = self.client.get(
            f"/semesters/{self.semester.pk}/lessons/add/?copy={self.tue_above.pk}"
        )
        self.assertContains(response, 'value="21-ПИ"')

    def test_edit(self):
        data = self.form_data(
            weekday=self.tue_above.weekday,
            start_time="10:45",
            end_time="12:20",
            week_type="above",
            group="21-ПИ",
            building="3",
            room="999",
        )
        response = self.client.post(
            f"/lessons/{self.tue_above.pk}/edit/", data)
        self.assertEqual(response.status_code, 302)
        self.tue_above.refresh_from_db()
        self.assertEqual(self.tue_above.room, "999")

    def test_delete(self):
        response = self.client.post(f"/lessons/{self.wed_every.pk}/delete/")
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Lesson.objects.filter(pk=self.wed_every.pk).exists())
