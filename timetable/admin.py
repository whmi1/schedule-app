from django.contrib import admin

from .models import (
    AcademicYear,
    AppSettings,
    DayOverride,
    Department,
    Lesson,
    LessonOverride,
    OccurrenceNote,
    Semester,
)


@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display = ("title", "start_date", "end_date", "anchor_monday")


@admin.register(Semester)
class SemesterAdmin(admin.ModelAdmin):
    list_display = ("title", "academic_year", "start_date", "end_date")
    list_filter = ("academic_year",)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "order")
    prepopulated_fields = {"slug": ("name",)}


class LessonOverrideInline(admin.TabularInline):
    model = LessonOverride
    extra = 0


class OccurrenceNoteInline(admin.TabularInline):
    model = OccurrenceNote
    extra = 0
    readonly_fields = ("updated_at",)


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = (
        "weekday",
        "start_time",
        "end_time",
        "week_type",
        "department",
        "group",
        "building",
        "room",
        "semester",
    )
    list_filter = ("semester", "department", "weekday", "week_type")
    search_fields = ("group", "building", "room")
    inlines = [LessonOverrideInline, OccurrenceNoteInline]


@admin.register(DayOverride)
class DayOverrideAdmin(admin.ModelAdmin):
    list_display = ("date", "action", "target_date", "reason")
    list_filter = ("action",)


@admin.register(LessonOverride)
class LessonOverrideAdmin(admin.ModelAdmin):
    list_display = ("date", "action", "lesson",
                    "new_date", "new_room", "reason")
    list_filter = ("action",)


@admin.register(OccurrenceNote)
class OccurrenceNoteAdmin(admin.ModelAdmin):
    list_display = ("date", "lesson", "text", "updated_at")
    search_fields = ("text", "lesson__group")


@admin.register(AppSettings)
class AppSettingsAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not AppSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
