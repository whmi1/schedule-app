from django.contrib import messages
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Max, ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .forms import AcademicYearForm, FacultyForm, SemesterForm
from .models import AcademicYear, Faculty, Semester
from .occurrence_views import _safe_next


def staff_required(view):
    # Неавторизованных отправляем на вход, а обычным пользователям возвращаем 403.
    @wraps(view)
    @login_required
    def wrapped(request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapped


# ---------- Учебные годы ----------

@staff_required
def year_create(request):
    next_url = _safe_next(request, reverse("timetable:settings"))
    form = AcademicYearForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        year = form.save()
        messages.success(request, f"Учебный год «{year.title}» создан.")
        return redirect(next_url)

    return render(
        request,
        "timetable/manage_form.html",
        {
            "form": form,
            "title": "Новый учебный год",
            "back_url": next_url,
            "next_url": next_url,
        },
    )


@staff_required
def year_edit(request, pk: int):
    year = get_object_or_404(AcademicYear, pk=pk)
    next_url = _safe_next(request, reverse("timetable:settings"))
    form = AcademicYearForm(request.POST or None, instance=year)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Учебный год обновлён.")
        return redirect(next_url)

    return render(
        request,
        "timetable/manage_form.html",
        {
            "form": form,
            "title": f"Учебный год {year.title}",
            "extra_note": (
                "Опорный понедельник определяет чередование недель «над чертой» и «под чертой». "
                "Изменение этой даты может поменять тип недели для всех занятий учебного года."
            ),
            "back_url": next_url,
            "next_url": next_url,
            "delete_url": reverse("timetable:year_delete", args=[year.pk]),
        },
    )


@staff_required
def year_delete(request, pk: int):
    year = get_object_or_404(AcademicYear, pk=pk)
    semester_count = year.semesters.count()
    can_delete = semester_count == 0

    if request.method == "POST":
        if not can_delete:
            messages.error(
                request, "Сначала удалите все семестры этого учебного года.")
            return redirect("timetable:year_edit", pk=year.pk)
        title = year.title
        year.delete()
        messages.success(request, f"Учебный год «{title}» удалён.")
        return redirect("timetable:settings")

    return render(
        request,
        "timetable/manage_confirm_delete.html",
        {
            "title": "Удалить учебный год?",
            "summary": f"{year.title} ({year.start_date:%d.%m.%Y} – {year.end_date:%d.%m.%Y})",
            "can_delete": can_delete,
            "block_reason": (
                f"К этому учебному году привязаны семестры ({semester_count}). "
                "Чтобы не потерять расписание случайно, сначала удалите семестры."
                if not can_delete
                else ""
            ),
            "cancel_url": reverse("timetable:year_edit", args=[year.pk]),
        },
    )


# ---------- Семестры ----------

@staff_required
def semester_create(request):
    has_years = AcademicYear.objects.exists()
    latest_year = AcademicYear.objects.first()
    initial = {"academic_year": latest_year} if latest_year else {}

    explicit_next = request.POST.get("next") or request.GET.get("next") or ""
    back_url = _safe_next(request, reverse("timetable:lesson_list"))

    form = SemesterForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        semester = form.save()
        messages.success(request, f"Семестр «{semester}» создан.")
        if explicit_next:
            return redirect(_safe_next(request, reverse("timetable:settings")))
        return redirect("timetable:lesson_list_for", semester_id=semester.pk)

    return render(
        request,
        "timetable/manage_form.html",
        {
            "form": form,
            "title": "Новый семестр",
            "back_url": back_url,
            "next_url": explicit_next,
            "no_academic_years": not has_years,
        },
    )


@staff_required
def semester_edit(request, pk: int):
    semester = get_object_or_404(
        Semester.objects.select_related("academic_year"), pk=pk)
    next_url = _safe_next(request, reverse("timetable:settings"))
    form = SemesterForm(request.POST or None, instance=semester)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Семестр обновлён.")
        return redirect(next_url)

    return render(
        request,
        "timetable/manage_form.html",
        {
            "form": form,
            "title": "Изменение семестра",
            "back_url": next_url,
            "next_url": next_url,
            "delete_url": reverse("timetable:semester_delete", args=[semester.pk]),
        },
    )


@staff_required
def semester_delete(request, pk: int):
    semester = get_object_or_404(
        Semester.objects.select_related("academic_year"), pk=pk)
    lesson_count = semester.lessons.count()

    can_delete = lesson_count == 0
    if request.method == "POST":
        if not can_delete:
            messages.error(
                request,
                "Нельзя удалить семестр, пока в нём есть занятия. "
                "Сначала перенесите или удалите занятия вручную.",
            )
            return redirect("timetable:semester_edit", pk=semester.pk)
        title = str(semester)
        semester.delete()
        messages.success(request, f"Семестр «{title}» удалён.")
        return redirect("timetable:settings")

    return render(
        request,
        "timetable/manage_confirm_delete.html",
        {
            "title": "Удалить семестр?",
            "summary": f"{semester} ({semester.start_date:%d.%m.%Y} – {semester.end_date:%d.%m.%Y})",
            "can_delete": can_delete,
            "block_reason": (
                f"В семестре есть занятия ({lesson_count}). Удаление заблокировано, "
                "чтобы случайно не потерять расписание. Сначала перенесите или удалите занятия."
                if lesson_count else ""
            ),
            "warning": "В этом семестре пока нет занятий." if not lesson_count else "",
            "cancel_url": reverse("timetable:semester_edit", args=[semester.pk]),
        },
    )


# ---------- Факультеты ----------

@staff_required
def faculty_create(request):
    next_url = _safe_next(request, reverse("timetable:settings"))
    max_order = Faculty.objects.aggregate(m=Max("order"))["m"]
    initial = {"order": 0 if max_order is None else max_order + 1}

    form = FacultyForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        faculty = form.save()
        messages.success(request, f"Факультет «{faculty.name}» добавлен.")
        return redirect(next_url)

    return render(
        request,
        "timetable/manage_form.html",
        {
            "form": form,
            "title": "Новый факультет",
            "back_url": next_url,
            "next_url": next_url,
        },
    )


@staff_required
def faculty_edit(request, pk: int):
    faculty = get_object_or_404(Faculty, pk=pk)
    next_url = _safe_next(request, reverse("timetable:settings"))
    form = FacultyForm(request.POST or None, instance=faculty)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Факультет обновлён.")
        return redirect(next_url)

    return render(
        request,
        "timetable/manage_form.html",
        {
            "form": form,
            "title": "Изменение факультета",
            "back_url": next_url,
            "next_url": next_url,
            "delete_url": reverse("timetable:faculty_delete", args=[faculty.pk]),
        },
    )


@staff_required
def faculty_delete(request, pk: int):
    faculty = get_object_or_404(Faculty, pk=pk)
    lesson_count = faculty.lessons.count()
    can_delete = lesson_count == 0

    if request.method == "POST":
        if not can_delete:
            messages.error(
                request, "Нельзя удалить факультет, пока к нему привязаны занятия.")
            return redirect("timetable:faculty_edit", pk=faculty.pk)
        name = faculty.name
        try:
            faculty.delete()
        except ProtectedError:
            messages.error(
                request, "Нельзя удалить факультет, пока к нему привязаны занятия.")
            return redirect("timetable:faculty_edit", pk=faculty.pk)
        messages.success(request, f"Факультет «{name}» удалён.")
        return redirect("timetable:settings")

    return render(
        request,
        "timetable/manage_confirm_delete.html",
        {
            "title": "Удалить факультет?",
            "summary": faculty.name,
            "can_delete": can_delete,
            "block_reason": (
                f"К этому факультету привязаны занятия ({lesson_count}). "
                "Сначала перенесите их на другой факультет или удалите."
                if not can_delete
                else ""
            ),
            "warning": "К факультету не привязаны занятия." if can_delete else "",
            "cancel_url": reverse("timetable:faculty_edit", args=[faculty.pk]),
        },
    )
