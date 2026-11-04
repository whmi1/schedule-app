from django.contrib.auth import get_user_model

from .tests import ScheduleTestCase


class WeekViewTests(ScheduleTestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            "teacher", password="secret-pass-123")

    def test_requires_login(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_week_above(self):
        self.client.force_login(self.user)
        response = self.client.get("/week/2026-10-28/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Над чертой")
        self.assertContains(response, "21-ПИ")
        self.assertNotContains(response, "22-ИТ")

    def test_week_below(self):
        self.client.force_login(self.user)
        response = self.client.get("/week/2026-11-04/")
        self.assertContains(response, "Под чертой")
        self.assertContains(response, "22-ИТ")
        self.assertNotContains(response, "21-ПИ")

    def test_bad_date_returns_404(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/week/not-a-date/").status_code, 404)
