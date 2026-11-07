from django.urls import path

from . import day_views, lesson_views, occurrence_views, views

app_name = "timetable"

urlpatterns = [
    path("", views.week_view, name="week"),
    path("week/<str:day>/", views.week_view, name="week_at"),
    path("day/", day_views.day_view, name="day"),
    path("day/<str:day>/", day_views.day_view, name="day_at"),
    path("occurrence/<int:lesson_id>/<str:day>/",
         occurrence_views.occurrence_detail, name="occurrence"),
    path("lessons/", lesson_views.lesson_list, name="lesson_list"),
    path("semesters/<int:semester_id>/lessons/",
         lesson_views.lesson_list, name="lesson_list_for"),
    path("semesters/<int:semester_id>/lessons/add/",
         lesson_views.lesson_create, name="lesson_create"),
    path("lessons/<int:pk>/edit/", lesson_views.lesson_edit, name="lesson_edit"),
    path("lessons/<int:pk>/delete/",
         lesson_views.lesson_delete, name="lesson_delete"),
    path("feed/<str:token>/daily.ics", views.daily_feed, name="daily_feed"),
    path("feed/<str:token>/departments/<slug:slug>.ics",
         views.department_feed, name="department_feed"),
]
