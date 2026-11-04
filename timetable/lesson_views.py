from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import LessonForm
from .models import Department, Lesson, Semester, Weekday


def current_semester() -> Semester | None:
    """Текущий семестр, иначе ближайший будущий, иначе последний прошедший."""
    today = timezone.localdate()
    qs = Semester.objects.select_related("academic_year")
    return (
        qs.filter(start_date__lte=today, end_date__gte=today).first()
        or qs.filter(start_date__gt=today).order_by("start_date").first()
        or qs.order_by("-end_date").first()
    )


@login_required
def lesson_list(request, semester_id: int | None = None):
    if semester_id is None:
        semester = current_semester()
    else:
        semester = get_object_or_404(
            Semester.objects.select_related("academic_year"), pk=semester_id)

    by_weekday = []
    if semester:
        lessons = list(
            semester.lessons.select_related("department").order_by(
                "weekday", "start_time", "week_type")
        )
        by_weekday = [
            {"label": label, "lessons": [
                lesson for lesson in lessons if lesson.weekday == value]}
            for value, label in Weekday.choices
        ]

    return render(
        request,
        "timetable/lessons.html",
        {
            "semester": semester,
            "semesters": Semester.objects.select_related("academic_year").order_by("-start_date"),
            "by_weekday": by_weekday,
        },
    )


@login_required
def lesson_create(request, semester_id: int):
    semester = get_object_or_404(Semester, pk=semester_id)

    initial = {}
    copy_id = request.GET.get("copy")
    if copy_id:
        source = get_object_or_404(Lesson, pk=copy_id, semester=semester)
        initial = {name: getattr(source, name)
                   for name in LessonForm.Meta.fields}

    form = LessonForm(request.POST or None, instance=Lesson(
        semester=semester), initial=initial)
    if request.method == "POST" and form.is_valid():
        lesson = form.save()
        messages.success(request, f"Занятие «{lesson.group}» добавлено.")
        return redirect("timetable:lesson_list_for", semester_id=semester.pk)

    return render(
        request,
        "timetable/lesson_form.html",
        {
            "form": form,
            "semester": semester,
            "title": "Новое занятие",
            "no_departments": not Department.objects.exists(),
        },
    )


@login_required
def lesson_edit(request, pk: int):
    lesson = get_object_or_404(
        Lesson.objects.select_related("semester"), pk=pk)
    form = LessonForm(request.POST or None, instance=lesson)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Изменения сохранены.")
        return redirect("timetable:lesson_list_for", semester_id=lesson.semester_id)

    return render(
        request,
        "timetable/lesson_form.html",
        {"form": form, "semester": lesson.semester,
            "lesson": lesson, "title": "Изменение занятия"},
    )


@login_required
def lesson_delete(request, pk: int):
    lesson = get_object_or_404(
        Lesson.objects.select_related("semester", "department"), pk=pk)
    if request.method == "POST":
        semester_id = lesson.semester_id
        lesson.delete()
        messages.success(request, "Занятие удалено.")
        return redirect("timetable:lesson_list_for", semester_id=semester_id)
    return render(request, "timetable/lesson_confirm_delete.html", {"lesson": lesson})
