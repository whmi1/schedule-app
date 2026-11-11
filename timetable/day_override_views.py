import datetime as dt

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import DayOverrideForm
from .models import DayOverride
from .occurrence_views import _safe_next
from .queries import semester_for
from .services import build_occurrences


def _parse(day: str) -> dt.date:
    try:
        return dt.date.fromisoformat(day)
    except ValueError:
        raise Http404


@login_required
def day_override_edit(request, day: str):
    date = _parse(day)
    semester = semester_for(date)
    override = DayOverride.objects.filter(date=date).first()

    form = DayOverrideForm(
        request.POST or None,
        instance=override or DayOverride(date=date),
        semester=semester,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Изменения дня сохранены.")
        return redirect("timetable:day_at", day=date.isoformat())

    # Занятия, которые по расписанию приходятся на этот день, — чтобы было видно,
    # что именно отменяется или переносится.
    affected = []
    if semester:
        affected = [
            o for o in build_occurrences(semester, include_cancelled=True) if o.original_date == date
        ]

    return render(
        request,
        "timetable/day_override.html",
        {"date": date, "form": form, "override": override, "affected": affected},
    )


@login_required
@require_POST
def day_override_delete(request, day: str):
    date = _parse(day)
    DayOverride.objects.filter(date=date).delete()
    messages.success(request, "День возвращён как по расписанию.")
    return redirect(_safe_next(request, reverse("timetable:day_at", args=[date.isoformat()])))
