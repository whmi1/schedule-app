import datetime as dt

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from .forms import OccurrenceNoteForm
from .models import Lesson, OccurrenceNote, WeekType
from .services import Occurrence, build_occurrences


def find_occurrence(lesson: Lesson, original_date: dt.date) -> Occurrence | None:
    """Занятие серии lesson, которое по шаблону приходится на original_date, с учётом исключений."""
    for occ in build_occurrences(lesson.semester):
        if occ.lesson.pk == lesson.pk and occ.original_date == original_date:
            return occ
    return None


def _safe_next(request, fallback: str) -> str:
    """Адрес возврата после сохранения. Чужие адреса не принимаем."""
    candidate = request.POST.get("next") or request.GET.get("next") or ""
    if candidate and url_has_allowed_host_and_scheme(
        candidate, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return candidate
    return fallback


@login_required
def occurrence_detail(request, lesson_id: int, day: str):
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

    next_url = _safe_next(request, reverse(
        "timetable:day_at", args=[occ.date.isoformat()]))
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
    }
    template = (
        "timetable/_occurrence_card.html"
        if request.GET.get("partial")
        else "timetable/occurrence_detail.html"
    )
    return render(request, template, context)
