from django.db import migrations, models


def rename_content_type_and_permissions(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")
    content_type = ContentType.objects.filter(
        app_label="timetable", model__in=["department", "faculty"]
    ).first()
    if content_type:
        content_type.model = "faculty"
        content_type.save(update_fields=["model"])
        for permission in Permission.objects.filter(content_type=content_type):
            permission.codename = permission.codename.replace("department", "faculty")
            permission.name = permission.name.replace("Кафедра", "Факультет").replace("кафедра", "факультет")
            permission.save(update_fields=["codename", "name"])


def reverse_content_type_and_permissions(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")
    content_type = ContentType.objects.filter(
        app_label="timetable", model="faculty"
    ).first()
    if content_type:
        content_type.model = "department"
        content_type.save(update_fields=["model"])
        for permission in Permission.objects.filter(content_type=content_type):
            permission.codename = permission.codename.replace("faculty", "department")
            permission.name = permission.name.replace("Факультет", "Кафедра").replace("факультет", "кафедра")
            permission.save(update_fields=["codename", "name"])


class Migration(migrations.Migration):
    dependencies = [("timetable", "0002_occurrencenote")]

    operations = [
        migrations.RenameModel(old_name="Department", new_name="Faculty"),
        migrations.RenameField(
            model_name="lesson", old_name="department", new_name="faculty"
        ),
        migrations.RunPython(
            rename_content_type_and_permissions, reverse_content_type_and_permissions
        ),
        migrations.AlterModelOptions(
            name="faculty",
            options={
                "verbose_name": "Факультет",
                "verbose_name_plural": "Факультеты",
                "ordering": ["order", "name"],
            },
        ),
        migrations.AlterField(
            model_name="lesson",
            name="faculty",
            field=models.ForeignKey(
                on_delete=models.PROTECT, related_name="lessons",
                to="timetable.faculty", verbose_name="Факультет"
            ),
        ),
    ]
