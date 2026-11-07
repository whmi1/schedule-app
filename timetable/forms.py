from django import forms
from django.core.exceptions import ValidationError

from .models import DayOverride, Lesson, LessonOverride

TIME_WIDGET = {"attrs": {"type": "time"}, "format": "%H:%M"}
DATE_WIDGET = {"attrs": {"type": "date"}, "format": "%Y-%m-%d"}


def _semester_range_error(semester) -> str:
    return (
        "Дата должна быть в пределах семестра: "
        f"{semester.start_date:%d.%m.%Y} – {semester.end_date:%d.%m.%Y}."
    )


class LessonForm(forms.ModelForm):
    class Meta:
        model = Lesson
        fields = [
            "department",
            "weekday",
            "start_time",
            "end_time",
            "week_type",
            "valid_from",
            "valid_to",
            "group",
            "building",
            "room",
            "lesson_type",
            "note",
        ]
        widgets = {
            "start_time": forms.TimeInput(**TIME_WIDGET),
            "end_time": forms.TimeInput(**TIME_WIDGET),
            "valid_from": forms.DateInput(**DATE_WIDGET),
            "valid_to": forms.DateInput(**DATE_WIDGET),
            "note": forms.Textarea(attrs={"rows": 2}),
        }
        labels = {
            "note": "Примечание ко всем занятиям",
        }
        help_texts = {
            "note": "Показывается у каждого занятия этой серии. Примечание к одной дате "
                    "добавляется в карточке занятия на вкладке «Неделя».",
        }

    def clean(self):
        cleaned = super().clean()
        semester = self.instance.semester if self.instance.semester_id else None
        if semester:
            for name in ("valid_from", "valid_to"):
                value = cleaned.get(name)
                if value and not (semester.start_date <= value <= semester.end_date):
                    self.add_error(name, _semester_range_error(semester))
        return cleaned


class OccurrenceNoteForm(forms.Form):
    text = forms.CharField(
        label="Примечание к этому занятию",
        required=False,
        max_length=1000,
        widget=forms.Textarea(
            attrs={"rows": 3, "placeholder": "Например: принести контрольные"}),
    )


class LessonOverrideForm(forms.ModelForm):
    """Перенос или изменение одного занятия в конкретную дату."""

    class Meta:
        model = LessonOverride
        fields = ["new_date", "new_start_time", "new_end_time",
                  "new_building", "new_room", "reason"]
        widgets = {
            "new_date": forms.DateInput(**DATE_WIDGET),
            "new_start_time": forms.TimeInput(**TIME_WIDGET),
            "new_end_time": forms.TimeInput(**TIME_WIDGET),
        }

    def __init__(self, *args, semester=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.semester = semester

    def clean(self):
        cleaned = super().clean()
        new_date = cleaned.get("new_date")
        if new_date and self.semester and not (
            self.semester.start_date <= new_date <= self.semester.end_date
        ):
            self.add_error("new_date", _semester_range_error(self.semester))
        return cleaned


class DayOverrideForm(forms.ModelForm):
    """Отмена или перенос всех занятий дня."""

    class Meta:
        model = DayOverride
        fields = ["action", "target_date", "reason"]
        widgets = {
            "action": forms.RadioSelect,
            "target_date": forms.DateInput(**DATE_WIDGET),
        }
        help_texts = {
            "target_date": "Только для переноса. В этот день пройдут занятия по расписанию исходного дня.",
        }

    def __init__(self, *args, semester=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.semester = semester

    def clean(self):
        cleaned = super().clean()
        if self.semester is None:
            raise ValidationError("Эта дата не входит ни в один семестр.")

        if cleaned.get("action") == DayOverride.Action.CANCEL:
            # Дата переноса при отмене не нужна, даже если её успели заполнить.
            cleaned["target_date"] = None
        else:
            target = cleaned.get("target_date")
            if target and not (self.semester.start_date <= target <= self.semester.end_date):
                self.add_error(
                    "target_date", _semester_range_error(self.semester))
        return cleaned
