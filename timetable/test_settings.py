import datetime as dt

from .models import AppSettings
from .test_exceptions import LoggedInCase


class SettingsTests(LoggedInCase):
    def test_page_shows_feed_links(self):
        token = AppSettings.load().feed_token
        response = self.client.get("/settings/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response, f"webcal://testserver/feed/{token}/daily.ics")
        self.assertNotContains(response, "/departments/")
        self.assertContains(response, "Подписка на общий календарь")
        self.assertContains(response, "Все занятия всех факультетов")

    def test_update_notification_settings(self):
        # daily_enabled не передан — значит, чекбокс снят.
        response = self.client.post(
            "/settings/", {"daily_time": "07:15",
                           "week_enabled": "on", "week_time": "06:00"}
        )
        self.assertEqual(response.status_code, 302)
        app = AppSettings.load()
        self.assertFalse(app.daily_enabled)
        self.assertEqual(app.daily_time, dt.time(7, 15))
        self.assertTrue(app.week_enabled)

    def test_regenerate_token_disables_old_links(self):
        old = AppSettings.load().feed_token
        response = self.client.post("/settings/token/")
        self.assertEqual(response.status_code, 302)
        new = AppSettings.load().feed_token
        self.assertNotEqual(old, new)
        self.assertEqual(self.client.get(
            f"/feed/{old}/daily.ics").status_code, 404)
        self.assertEqual(self.client.get(
            f"/feed/{new}/daily.ics").status_code, 200)
