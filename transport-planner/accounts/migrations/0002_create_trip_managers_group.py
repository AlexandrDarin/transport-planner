from django.db import migrations


def create_trip_manager_group(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    ContentType = apps.get_model("contenttypes", "ContentType")

    content_type, _ = ContentType.objects.get_or_create(
        app_label="trips_app",
        model="trip",
    )
    permission_names = {
        "view_trip": "Может просматривать все поездки",
        "change_trip": "Может изменять любые поездки",
        "cancel_trip": "Может отменять любые поездки",
    }
    permissions = []
    for codename, name in permission_names.items():
        permission, _ = Permission.objects.get_or_create(
            codename=codename,
            content_type=content_type,
            defaults={"name": name},
        )
        permissions.append(permission)

    group, _ = Group.objects.get_or_create(name="Менеджеры поездок")
    group.permissions.add(*permissions)


def remove_trip_manager_group(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(name="Менеджеры поездок").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        ("trips_app", "0002_alter_trip_options_trip_owner"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [
        migrations.RunPython(
            create_trip_manager_group,
            remove_trip_manager_group,
        ),
    ]
