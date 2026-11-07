import datetime as dt

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import LessonOverrideForm, OccurrenceNoteForm
from .models import DayOverride, Lesson, LessonOverride, OccurrenceNote, WeekType
from .services import Occurrence, build_occurrences


def find_occurrence(lesson: Lesson, original_date: dt.date) -> Occurrence | None:
    """Занятие серии lesson, которое по шаблону приходится на original_date, с учётом исключений."""
    for occ in build_occurrences(lesson.semester, include_cancelled=True):
        if occ.lesson.pk == lesson.pk and occ.original_date == original_date:
            return occ
    return None


def _load(lesson_id: int, day: str) -> tuple[Lesson, dt.date, Occurrence]:
    lesson = get_object_or_404(
        Lesson.objects.select_related("semester__academic_year", "department"), pk=lesson_id
    )
    try:
        original_date = dt.date.fromisoformat(day)
    except ValueError:
        raise Http404
    occ = find_occurrence(lesson, original_date)
    if occ is None:
        raise Http404("Занятия в эту дату нет")
    return lesson, original_date, occ


def _safe_next(request, fallback: str) -> str:
    """Адрес возврата после сохранения. Чужие адреса не принимаем."""
    candidate = request.POST.get("next") or request.GET.get("next") or ""
    if candidate and url_has_allowed_host_and_scheme(
        candidate, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return candidate
    return fallback


def _day_url(day: dt.date) -> str:
    return reverse("timetable:day_at", args=[day.isoformat()])


@login_required
def occurrence_detail(request, lesson_id: int, day: str):
    lesson, original_date, occ = _load(lesson_id, day)
    next_url = _safe_next(request, _day_url(occ.date))
    note = OccurrenceNote.objects.filter(
        lesson=lesson, date=original_date).first()

    form = OccurrenceNoteForm(request.POST or None, initial={
                              "text": note.text if note else ""})
    if request.method == "POST" and form.is_valid():
        text = form.cleaned_data["text"].strip()
        if text:
            OccurrenceNote.objects.update_or_create(
                lesson=lesson, date=original_date, defaults={"text": text}
            )
            messages.success(request, "Примечание сохранено.")
        elif note:
            note.delete()
            messages.success(request, "Примечание удалено.")
        return redirect(next_url)

    week_type = lesson.semester.academic_year.week_type_for(original_date)
    context = {
        "occ": occ,
        "lesson": lesson,
        "form": form,
        "next_url": next_url,
        "week_type": week_type,
        "week_type_label": WeekType(week_type).label,
        "lesson_override": LessonOverride.objects.filter(lesson=lesson, date=original_date).first(),
        "day_override": DayOverride.objects.filter(date=original_date).first(),
    }
    template = (
        "timetable/_occurrence_card.html"
        if request.GET.get("partial")
        else "timetable/occurrence_detail.html"
    )
    return render(request, template, context)


@login_required
@require_POST
def occurrence_cancel(request, lesson_id: int, day: str):
    lesson, original_date, occ = _load(lesson_id, day)
    LessonOverride.objects.update_or_create(
        lesson=lesson,
        date=original_date,
        defaults={
            "action": LessonOverride.Action.CANCEL,
            "new_date": None,
            "new_start_time": None,
            "new_end_time": None,
            "new_building": "",
            "new_room": "",
            "reason": request.POST.get("reason", "").strip()[:200],
        },
    )
    messages.success(request, "Занятие отменено.")
    return redirect(_safe_next(request, _day_url(occ.date)))


@login_required
@require_POST
def occurrence_restore(request, lesson_id: int, day: str):
    lesson, original_date, _ = _load(lesson_id, day)
    LessonOverride.objects.filter(lesson=lesson, date=original_date).delete()
    messages.success(request, "Занятие возвращено как по расписанию.")
    return redirect(_safe_next(request, _day_url(original_date)))


@login_required
def occurrence_change(request, lesson_id: int, day: str):
    lesson, original_date, occ = _load(lesson_id, day)
    next_url = _safe_next(request, _day_url(occ.date))

    instance = (
        LessonOverride.objects.filter(
            lesson=lesson, date=original_date).first()
        or LessonOverride(lesson=lesson, date=original_date)
    )
    instance.action = LessonOverride.Action.CHANGE

    form = LessonOverrideForm(request.POST or None,
                              instance=instance, semester=lesson.semester)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Изменения для этой даты сохранены.")
        return redirect(next_url)

    return render(
        request,
        "timetable/occurrence_change.html",
        {"form": form, "occ": occ, "lesson": lesson, "next_url": next_url},
    )
