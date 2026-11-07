import secrets
from datetime import time, timedelta

from django.core.exceptions import ValidationError
from django.db import models


class WeekType(models.TextChoices):
    ABOVE = "above", "Над чертой"
    BELOW = "below", "Под чертой"
    EVERY = "every", "Каждую неделю"


class Weekday(models.IntegerChoices):
    MONDAY = 0, "Понедельник"
    TUESDAY = 1, "Вторник"
    WEDNESDAY = 2, "Среда"
    THURSDAY = 3, "Четверг"
    FRIDAY = 4, "Пятница"
    SATURDAY = 5, "Суббота"


def generate_feed_token() -> str:
    return secrets.token_urlsafe(32)


class AcademicYear(models.Model):
    """Учебный год. Задаёт опорную неделю «над чертой», от которой чередуются недели."""

    title = models.CharField("Название", max_length=20,
                             unique=True, help_text="Например, 2026/2027")
    start_date = models.DateField(
        "Начало учебного года", help_text="Обычно 1 сентября")
    end_date = models.DateField("Конец учебного года")
    anchor_monday = models.DateField(
        "Понедельник первой недели «над чертой»",
        blank=True,
        help_text="Если оставить пустым, будет взят понедельник недели, в которую входит начало учебного года.",
    )

    class Meta:
        verbose_name = "Учебный год"
        verbose_name_plural = "Учебные годы"
        ordering = ["-start_date"]

    def __str__(self) -> str:
        return self.title

    def clean(self):
        if self.start_date and self.end_date and self.end_date <= self.start_date:
            raise ValidationError(
                {"end_date": "Конец учебного года должен быть позже начала."})
        if self.anchor_monday and self.anchor_monday.weekday() != 0:
            raise ValidationError(
                {"anchor_monday": "Дата должна быть понедельником."})

    def save(self, *args, **kwargs):
        if not self.anchor_monday and self.start_date:
            self.anchor_monday = self.start_date - \
                timedelta(days=self.start_date.weekday())
        super().save(*args, **kwargs)

    def week_type_for(self, day) -> str:
        """Тип недели для даты: чётное число недель от опорной — «над чертой»."""
        weeks_passed = (day - self.anchor_monday).days // 7
        return WeekType.ABOVE if weeks_passed % 2 == 0 else WeekType.BELOW


class Semester(models.Model):
    academic_year = models.ForeignKey(
        AcademicYear, on_delete=models.CASCADE, related_name="semesters", verbose_name="Учебный год"
    )
    title = models.CharField("Название", max_length=100,
                             help_text="Например, Осенний семестр")
    start_date = models.DateField("Начало семестра")
    end_date = models.DateField("Конец семестра")

    class Meta:
        verbose_name = "Семестр"
        verbose_name_plural = "Семестры"
        ordering = ["-start_date"]

    def __str__(self) -> str:
        return f"{self.title} ({self.academic_year})"

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError(
                {"end_date": "Конец семестра не может быть раньше начала."})


class Department(models.Model):
    """Кафедра. У каждой — своя подписка, то есть отдельный цветной календарь на iPhone."""

    name = models.CharField("Название", max_length=200, unique=True)
    slug = models.SlugField(
        "Код для адреса подписки",
        unique=True,
        help_text="Латиницей, без пробелов. Например, it или economics.",
    )
    order = models.PositiveSmallIntegerField("Порядок", default=0)

    class Meta:
        verbose_name = "Кафедра"
        verbose_name_plural = "Кафедры"
        ordering = ["order", "name"]

    def __str__(self) -> str:
        return self.name


class Lesson(models.Model):
    """Занятие в шаблоне недели. Из шаблонов сервер разворачивает конкретные даты семестра."""

    semester = models.ForeignKey(
        Semester, on_delete=models.CASCADE, related_name="lessons", verbose_name="Семестр"
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="lessons", verbose_name="Кафедра"
    )
    weekday = models.IntegerField("День недели", choices=Weekday.choices)
    start_time = models.TimeField("Начало")
    end_time = models.TimeField("Конец")
    week_type = models.CharField(
        "Неделя", max_length=10, choices=WeekType.choices, default=WeekType.EVERY)
    group = models.CharField("Группа", max_length=100)
    building = models.CharField("Корпус", max_length=100)
    room = models.CharField("Аудитория", max_length=100)
    lesson_type = models.CharField("Тип занятия", max_length=100, blank=True)
    note = models.TextField("Примечание", blank=True)
    valid_from = models.DateField(
        "Действует с", null=True, blank=True, help_text="Пусто — с начала семестра."
    )
    valid_to = models.DateField(
        "Действует по", null=True, blank=True, help_text="Пусто — до конца семестра."
    )

    class Meta:
        verbose_name = "Занятие"
        verbose_name_plural = "Занятия"
        ordering = ["weekday", "start_time"]

    def __str__(self) -> str:
        return (
            f"{self.get_weekday_display()} {self.start_time:%H:%M}, "
            f"{self.group} ({self.get_week_type_display()})"
        )

    def clean(self):
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError(
                {"end_time": "Конец занятия должен быть позже начала."})
        if self.valid_from and self.valid_to and self.valid_to < self.valid_from:
            raise ValidationError(
                {"valid_to": "Дата окончания не может быть раньше даты начала."})


class DayOverride(models.Model):
    """Исключение на целый день: отменить все занятия или перенести их на другую дату."""

    class Action(models.TextChoices):
        CANCEL = "cancel", "Отменить все занятия"
        MOVE = "move", "Перенести все занятия на другую дату"

    date = models.DateField("Дата", unique=True)
    action = models.CharField(
        "Действие", max_length=10, choices=Action.choices)
    target_date = models.DateField("Перенести на", null=True, blank=True)
    reason = models.CharField("Причина", max_length=200, blank=True)

    class Meta:
        verbose_name = "Исключение на день"
        verbose_name_plural = "Исключения на день"
        ordering = ["date"]

    def __str__(self) -> str:
        if self.action == self.Action.MOVE:
            return f"{self.date:%d.%m.%Y} → {self.target_date:%d.%m.%Y}"
        return f"{self.date:%d.%m.%Y}: отмена"

    def clean(self):
        if self.action == self.Action.MOVE:
            if not self.target_date:
                raise ValidationError(
                    {"target_date": "Укажите дату, на которую переносятся занятия."})
            if self.target_date == self.date:
                raise ValidationError(
                    {"target_date": "Дата переноса совпадает с исходной."})
        elif self.target_date:
            raise ValidationError(
                {"target_date": "Для отмены дата переноса не указывается."})


class LessonOverride(models.Model):
    """Исключение для одного занятия в конкретную дату: отмена или изменение."""

    class Action(models.TextChoices):
        CANCEL = "cancel", "Отменить"
        CHANGE = "change", "Изменить"

    lesson = models.ForeignKey(
        Lesson, on_delete=models.CASCADE, related_name="overrides", verbose_name="Занятие"
    )
    date = models.DateField("Дата занятия по расписанию")
    action = models.CharField(
        "Действие", max_length=10, choices=Action.choices)
    new_date = models.DateField("Новая дата", null=True, blank=True)
    new_start_time = models.TimeField("Новое начало", null=True, blank=True)
    new_end_time = models.TimeField("Новый конец", null=True, blank=True)
    new_building = models.CharField("Новый корпус", max_length=100, blank=True)
    new_room = models.CharField("Новая аудитория", max_length=100, blank=True)
    reason = models.CharField("Причина", max_length=200, blank=True)

    class Meta:
        verbose_name = "Исключение для занятия"
        verbose_name_plural = "Исключения для занятий"
        ordering = ["date"]
        constraints = [
            models.UniqueConstraint(
                fields=["lesson", "date"], name="unique_lesson_override_per_date"),
        ]

    def __str__(self) -> str:
        return f"{self.date:%d.%m.%Y}: {self.get_action_display().lower()} — {self.lesson}"

    def clean(self):
        if self.lesson_id and self.date and self.date.weekday() != self.lesson.weekday:
            raise ValidationError(
                {"date": f"Это занятие проходит в {self.lesson.get_weekday_display().lower()}, а выбранная дата — другой день недели."}
            )
        if self.action == self.Action.CHANGE:
            changed = [self.new_date, self.new_start_time,
                       self.new_end_time, self.new_building, self.new_room]
            if not any(changed):
                raise ValidationError(
                    "Для изменения укажите хотя бы одно новое значение.")
            start = self.new_start_time or (
                self.lesson.start_time if self.lesson_id else None)
            end = self.new_end_time or (
                self.lesson.end_time if self.lesson_id else None)
            if start and end and end <= start:
                raise ValidationError(
                    {"new_end_time": "Конец занятия должен быть позже начала."})


class OccurrenceNote(models.Model):
    """
    Примечание к одному занятию в конкретную дату, например «принести контрольные».

    Привязано к исходной дате по шаблону, поэтому сохраняется при переносе занятия.
    """

    lesson = models.ForeignKey(
        Lesson, on_delete=models.CASCADE, related_name="date_notes", verbose_name="Занятие"
    )
    date = models.DateField("Дата занятия по расписанию")
    text = models.TextField("Примечание")
    updated_at = models.DateTimeField("Изменено", auto_now=True)

    class Meta:
        verbose_name = "Примечание к занятию"
        verbose_name_plural = "Примечания к занятиям"
        ordering = ["date"]
        constraints = [
            models.UniqueConstraint(
                fields=["lesson", "date"], name="unique_occurrence_note"),
        ]

    def __str__(self) -> str:
        return f"{self.date:%d.%m.%Y}: {self.lesson.group}"


class AppSettings(models.Model):
    """Настройки приложения. Всегда одна запись с pk=1."""

    feed_token = models.CharField(
        "Секретный токен подписок", max_length=64, unique=True, default=generate_feed_token
    )
    daily_enabled = models.BooleanField(
        "Уведомление с расписанием на день", default=True)
    daily_time = models.TimeField(
        "Время уведомления о расписании", default=time(6, 0))
    week_enabled = models.BooleanField(
        "Уведомление о типе недели по понедельникам", default=True)
    week_time = models.TimeField(
        "Время уведомления о типе недели", default=time(6, 0))

    class Meta:
        verbose_name = "Настройки"
        verbose_name_plural = "Настройки"

    def __str__(self) -> str:
        return "Настройки"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "AppSettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
