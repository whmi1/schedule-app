from .models import DayOverride, LessonOverride
from .services import build_occurrences
from .test_exceptions import LoggedInCase
from .tests import d


class UndoTests(LoggedInCase):
    def test_undo_day_move_from_moved_lesson_card(self):
        DayOverride.objects.create(
            date=d("2026-11-04"), action=DayOverride.Action.MOVE, target_date=d("2026-11-07")
        )
        card = self.client.get(
            f"/occurrence/{self.wed_every.pk}/2026-11-04/?partial=1")
        self.assertContains(card, "Отменить перенос дня")

        response = self.client.post(
            "/day-override/2026-11-04/delete/", {"next": "/week/2026-11-07/"})
        self.assertRedirects(response, "/week/2026-11-07/",
                             fetch_redirect_response=False)

        self.assertFalse(DayOverride.objects.exists())
        back = build_occurrences(
            self.semester, d("2026-11-04"), d("2026-11-04"))
        self.assertEqual([o.lesson for o in back], [self.wed_every])

    def test_restore_day_cancel_from_card(self):
        DayOverride.objects.create(
            date=d("2026-11-04"), action=DayOverride.Action.CANCEL)
        card = self.client.get(
            f"/occurrence/{self.wed_every.pk}/2026-11-04/?partial=1")
        self.assertContains(card, "Вернуть день как по расписанию")

    def test_undo_single_lesson_move(self):
        LessonOverride.objects.create(
            lesson=self.tue_above, date=d("2026-10-27"),
            action=LessonOverride.Action.CHANGE, new_date=d("2026-10-29"),
        )
        card = self.client.get(
            f"/occurrence/{self.tue_above.pk}/2026-10-27/?partial=1")
        self.assertContains(card, "Отменить перенос и изменения")

        self.client.post(
            f"/occurrence/{self.tue_above.pk}/2026-10-27/restore/")
        back = build_occurrences(
            self.semester, d("2026-10-27"), d("2026-10-27"))
        self.assertEqual([o.lesson for o in back], [self.tue_above])

    def test_cancelled_lesson_shows_return_button(self):
        LessonOverride.objects.create(
            lesson=self.tue_above, date=d("2026-10-27"), action=LessonOverride.Action.CANCEL
        )
        card = self.client.get(
            f"/occurrence/{self.tue_above.pk}/2026-10-27/?partial=1")
        self.assertContains(card, "Вернуть занятие")
