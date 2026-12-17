from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils.text import slugify

from .models import AcademicYear, DayOverride, Faculty, Lesson, LessonOverride, Semester

_CYRILLIC_TO_LATIN = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "і": "i", "ў": "u",
}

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
            "faculty",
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


def generate_faculty_slug(name: str) -> str:
    transliterated = "".join(_CYRILLIC_TO_LATIN.get(ch, ch)
                             for ch in name.lower())
    base = slugify(transliterated)[:42] or "faculty"
    candidate = base
    suffix = 2
    while Faculty.objects.filter(slug=candidate).exists():
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


class AcademicYearForm(forms.ModelForm):
    class Meta:
        model = AcademicYear
        fields = ["title", "start_date", "end_date", "anchor_monday"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Например, 2026/2027"}),
            "start_date": forms.DateInput(**DATE_WIDGET),
            "end_date": forms.DateInput(**DATE_WIDGET),
            "anchor_monday": forms.DateInput(**DATE_WIDGET),
        }

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("start_date"), cleaned.get("end_date")
        if self.instance.pk and start and end:
            outside = self.instance.semesters.exclude(
                start_date__gte=start, end_date__lte=end
            )
            if outside.exists():
                self.add_error(
                    None,
                    "Нельзя изменить границы учебного года так, чтобы существующий семестр "
                    "оказался за его пределами. Сначала отредактируйте семестры.",
                )
        return cleaned


class SemesterForm(forms.ModelForm):
    class Meta:
        model = Semester
        fields = ["academic_year", "title", "start_date", "end_date"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Например, Осенний семестр"}),
            "start_date": forms.DateInput(**DATE_WIDGET),
            "end_date": forms.DateInput(**DATE_WIDGET),
        }

    def clean(self):
        cleaned = super().clean()
        year = cleaned.get("academic_year")
        start = cleaned.get("start_date")
        end = cleaned.get("end_date")
        if year:
            for field_name, value in (("start_date", start), ("end_date", end)):
                if value and not (year.start_date <= value <= year.end_date):
                    self.add_error(
                        field_name,
                        "Дата должна быть в пределах учебного года: "
                        f"{year.start_date:%d.%m.%Y} – {year.end_date:%d.%m.%Y}.",
                    )
        if start and end and end < start:
            self.add_error("end_date", "Конец семестра не может быть раньше начала.")
        if start and end:
            overlaps = Semester.objects.filter(
                start_date__lte=end, end_date__gte=start
            )
            if self.instance.pk:
                overlaps = overlaps.exclude(pk=self.instance.pk)
                # При сдвиге границ нельзя оставить существующие занятия и
                # исключения за пределами нового семестра.
                lessons = self.instance.lessons.all()
                if lessons.filter(Q(valid_from__lt=start) | Q(valid_to__gt=end)).exists():
                    self.add_error(
                        None,
                        "Новые границы выходят за период действия отдельных занятий. "
                        "Сначала скорректируйте даты действия занятий.",
                    )
                if lessons.filter(
                    Q(overrides__date__lt=start) | Q(overrides__date__gt=end)
                    | Q(overrides__new_date__lt=start) | Q(overrides__new_date__gt=end)
                ).exists():
                    self.add_error(
                        None,
                        "Новые границы выходят за даты существующих переносов занятий. "
                        "Сначала скорректируйте переносы.",
                    )
                if lessons.filter(date_notes__date__lt=start).exists() or lessons.filter(date_notes__date__gt=end).exists():
                    self.add_error(
                        None,
                        "Новые границы выходят за даты существующих примечаний к занятиям.",
                    )
            if overlaps.exists():
                self.add_error(
                    None, "Даты семестра пересекаются с другим существующим семестром."
                )
        return cleaned


class FacultyForm(forms.ModelForm):
    class Meta:
        model = Faculty
        fields = ["name", "order"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Например, Факультет физвоспитания"}),
        }
        help_texts = {
            "order": "Влияет на порядок в списке и цвет блока в расписании дня.",
        }

    def save(self, commit=True):
        faculty = super().save(commit=False)
        if not faculty.pk:
            faculty.slug = generate_faculty_slug(faculty.name)
        if commit:
            faculty.save()
        return faculty
