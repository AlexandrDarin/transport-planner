from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Добавляет существующего пользователя в группу менеджеров поездок."

    def add_arguments(self, parser):
        parser.add_argument("username", help="Логин пользователя")

    def handle(self, *args, **options):
        username = options["username"]
        User = get_user_model()
        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist as exc:
            raise CommandError(f"Пользователь {username!r} не найден.") from exc

        try:
            group = Group.objects.get(name="Менеджеры поездок")
        except Group.DoesNotExist as exc:
            raise CommandError(
                "Группа не найдена. Сначала выполните python manage.py migrate."
            ) from exc

        user.groups.add(group)
        self.stdout.write(self.style.SUCCESS(
            f"Пользователь {username} добавлен в группу «{group.name}»."
        ))
