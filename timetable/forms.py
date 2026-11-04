from django import forms

from .models import Lesson

TIME_WIDGET = {"attrs": {"type": "time"}, "format": "%H:%M"}
DATE_WIDGET = {"attrs": {"type": "date"}, "format": "%Y-%m-%d"}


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

    def clean(self):
        cleaned = super().clean()
        semester = self.instance.semester if self.instance.semester_id else None
        if semester:
            for name in ("valid_from", "valid_to"):
                value = cleaned.get(name)
                if value and not (semester.start_date <= value <= semester.end_date):
                    self.add_error(
                        name,
                        "Дата должна быть в пределах семестра: "
                        f"{semester.start_date:%d.%m.%Y} – {semester.end_date:%d.%m.%Y}.",
                    )
        return cleaned
