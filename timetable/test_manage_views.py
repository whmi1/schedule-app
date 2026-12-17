from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import AcademicYear, Faculty, Lesson, Semester
from .tests import ScheduleTestCase, d


class ManagementAccessTests(TestCase):
    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(reverse("timetable:year_create"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_regular_user_cannot_open_management_routes(self):
        user = get_user_model().objects.create_user("regular", password="pass-12345")
        self.client.force_login(user)
        response = self.client.get(reverse("timetable:year_create"))
        self.assertEqual(response.status_code, 403)

    def test_staff_can_open_management_routes(self):
        user = get_user_model().objects.create_user(
            "admin", password="pass-12345", is_staff=True
        )
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("timetable:year_create")).status_code, 200)


class ManagementCrudTests(ScheduleTestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            "admin", password="pass-12345", is_staff=True
        )
        self.client.force_login(user)

    def test_create_faculty_generates_slug(self):
        response = self.client.post(reverse("timetable:faculty_create"), {
            "name": "Факультет компьютерных систем", "order": 3,
        })
        self.assertEqual(response.status_code, 302)
        faculty = Faculty.objects.get(name="Факультет компьютерных систем")
        self.assertEqual(faculty.slug, "fakultet-kompyuternykh-sistem")

    def test_faculty_with_lessons_cannot_be_deleted(self):
        response = self.client.post(reverse(
            "timetable:faculty_delete", args=[self.faculty.pk]
        ))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Faculty.objects.filter(pk=self.faculty.pk).exists())
        self.assertTrue(Lesson.objects.filter(faculty=self.faculty).exists())

    def test_empty_faculty_can_be_deleted(self):
        faculty = Faculty.objects.create(name="Временный факультет", slug="temporary")
        response = self.client.post(reverse("timetable:faculty_delete", args=[faculty.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Faculty.objects.filter(pk=faculty.pk).exists())

    def test_semester_with_lessons_cannot_be_deleted(self):
        response = self.client.post(reverse(
            "timetable:semester_delete", args=[self.semester.pk]
        ))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Semester.objects.filter(pk=self.semester.pk).exists())
        self.assertTrue(Lesson.objects.filter(semester=self.semester).exists())

    def test_semester_dates_must_not_overlap(self):
        response = self.client.post(reverse("timetable:semester_create"), {
            "academic_year": self.year.pk,
            "title": "Пересекающийся семестр",
            "start_date": "2026-12-01",
            "end_date": "2027-02-01",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "пересекаются с другим существующим семестром")

    def test_academic_year_cannot_exclude_existing_semester(self):
        response = self.client.post(reverse(
            "timetable:year_edit", args=[self.year.pk]
        ), {
            "title": "2026/2027",
            "start_date": "2026-09-15",
            "end_date": "2027-06-30",
            "anchor_monday": "2026-08-31",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "существующий семестр оказался за его пределами")
        self.year.refresh_from_db()
        self.assertEqual(self.year.start_date, d("2026-09-01"))

class ManagementSettingsTemplateTests(ScheduleTestCase):
    def test_staff_sees_management_sections(self):
        user = get_user_model().objects.create_user(
            "staff-settings", password="pass-12345", is_staff=True
        )
        self.client.force_login(user)
        response = self.client.get(reverse("timetable:settings"))
        self.assertContains(response, "Учебные годы и семестры")
        self.assertContains(response, "Факультеты")
        self.assertContains(response, "Факультет ИТ")

    def test_regular_user_does_not_see_management_sections(self):
        user = get_user_model().objects.create_user(
            "user-settings", password="pass-12345"
        )
        self.client.force_login(user)
        response = self.client.get(reverse("timetable:settings"))
        self.assertNotContains(response, "Учебные годы и семестры")
        self.assertNotContains(response, "+ Факультет")
