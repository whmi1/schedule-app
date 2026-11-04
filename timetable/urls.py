from django.urls import path

from . import views

app_name = "timetable"

urlpatterns = [
    path("", views.week_view, name="week"),
    path("week/<str:day>/", views.week_view, name="week_at"),
    path("feed/<str:token>/daily.ics", views.daily_feed, name="daily_feed"),
    path("feed/<str:token>/departments/<slug:slug>.ics",
         views.department_feed, name="department_feed"),
]
