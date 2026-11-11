from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .models import AppSettings, Department, generate_feed_token

TIME_WIDGET = {"attrs": {"type": "time"}, "format": "%H:%M"}


class AppSettingsForm(forms.ModelForm):
    class Meta:
        model = AppSettings
        fields = ["daily_enabled", "daily_time", "week_enabled", "week_time"]
        widgets = {
            "daily_time": forms.TimeInput(**TIME_WIDGET),
            "week_time": forms.TimeInput(**TIME_WIDGET),
        }


def _feeds(request, token: str) -> list[dict]:
    """Ссылки подписок: https — для копирования, webcal — чтобы iPhone сразу предложил подписаться."""
    feeds = [
        {
            "title": "Расписание",
            "note": "Утреннее расписание на день и тип недели. Нужен с включёнными напоминаниями.",
            "path": reverse("timetable:daily_feed", args=[token]),
        }
    ]
    for department in Department.objects.all():
        feeds.append(
            {
                "title": department.name,
                "note": "Занятия кафедры.",
                "path": reverse("timetable:department_feed", args=[token, department.slug]),
            }
        )
    for feed in feeds:
        feed["https"] = request.build_absolute_uri(feed["path"])
        feed["webcal"] = "webcal://" + feed["https"].split("://", 1)[1]
    return feeds


@login_required
def settings_view(request):
    app = AppSettings.load()
    form = AppSettingsForm(request.POST or None, instance=app)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(
            request, "Настройки уведомлений сохранены. На iPhone они применятся при следующем обновлении подписки.")
        return redirect("timetable:settings")

    return render(
        request,
        "timetable/settings.html",
        {"form": form, "feeds": _feeds(request, app.feed_token)},
    )


@login_required
@require_POST
def regenerate_token(request):
    app = AppSettings.load()
    app.feed_token = generate_feed_token()
    app.save()
    messages.warning(
        request, "Создан новый ключ. Подпишитесь на календари заново, старые подписки больше не обновляются.")
    return redirect("timetable:settings")
