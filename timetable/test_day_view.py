import datetime as dt

from django.contrib.auth import get_user_model

from .day_layout import hour_range, layout_day
from .services import Occurrence
from .tests import ScheduleTestCase, d


def occ(lesson, start: str, end: str) -> Occurrence:
    return Occurrence(
        lesson=lesson,
        original_date=d("2026-10-27"),
        date=d("2026-10-27"),
        start_time=dt.time.fromisoformat(start),
        end_time=dt.time.fromisoformat(end),
        building="1",
        room="101",
        is_changed=False,
    )


class LayoutTests(ScheduleTestCase):
    def test_sequential_lessons_take_full_width(self):
        blocks = layout_day(
            [occ(self.tue_above, "09:00", "10:35"), occ(
                self.tue_below, "10:45", "12:20")], 8
        )
        self.assertEqual([b.columns for b in blocks], [1, 1])
        self.assertEqual(blocks[0].top, 60)
        self.assertEqual(blocks[0].height, 95)

    def test_overlapping_lessons_share_width(self):
        blocks = layout_day(
            [occ(self.tue_above, "10:45", "12:20"), occ(
                self.tue_below, "11:00", "12:00")], 8
        )
        self.assertEqual([b.columns for b in blocks], [2, 2])
        self.assertEqual(sorted(b.column for b in blocks), [0, 1])
        self.assertEqual(blocks[1].left_pct, 50.0)

    def test_hour_range_expands_for_late_lessons(self):
        self.assertEqual(hour_range([]), (8, 18))
        self.assertEqual(hour_range(
            [occ(self.tue_above, "07:30", "19:10")]), (7, 20))


class DayViewTests(ScheduleTestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            "teacher", password="secret-pass-123")
        self.client.force_login(user)

    def test_requires_login(self):
        self.client.logout()
        self.assertEqual(self.client.get("/day/").status_code, 302)

    def test_shows_lessons_of_selected_day(self):
        response = self.client.get("/day/2026-10-27/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "21-ПИ")
        self.assertNotContains(response, "23-ЭК")  # среда, другой день
        self.assertContains(response, "Над чертой")
        self.assertContains(response, 'class="day-chip', count=7)

    def test_css_numbers_use_dot(self):
        response = self.client.get("/day/2026-10-27/")
        self.assertNotContains(response, "0,0%")
        self.assertContains(response, "left: 0.0%")
