"""Функциональные проверки пользовательской подсистемы ПР14."""

from datetime import timedelta
from pathlib import Path
import tempfile

import pytest
from django.core import mail
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone

from routes_app.models import Route
from stops_app.models import Stop
from trips_app.models import Trip
from users_app.models import Passenger

pytestmark = pytest.mark.django_db


def user_data(username="new-user", email="new-user@example.test"):
    return {
        "username": username,
        "name": "Тестовый пользователь",
        "email": email,
        "password1": "Safe-pass-2026!",
        "password2": "Safe-pass-2026!",
    }


def create_trip(owner=None):
    route = Route.objects.create(
        number=f"R-{Trip.objects.count() + 1}",
        transport_type="Автобус",
        base_price="50.00",
        travel_time_minutes=20,
    )
    passenger = Passenger.objects.create(
        name="Тестовый пассажир", age=30, has_benefits=False
    )
    start = Stop.objects.create(name="Начальная", city="Тестоград")
    finish = Stop.objects.create(name="Конечная", city="Тестоград")
    return Trip.objects.create(
        route=route,
        passenger=passenger,
        origin_stop=start,
        destination_stop=finish,
        trip_date=timezone.localdate() + timedelta(days=3),
        owner=owner,
    )


def test_registration_creates_user_and_shows_confirmation():
    client = Client()
    response = client.post(reverse("accounts:register"), user_data())
    assert response.status_code == 302
    assert response.url == reverse("accounts:register_done")

    user = get_user_model().objects.get(username="new-user")
    assert user.name == "Тестовый пользователь"
    assert user.email == "new-user@example.test"
    assert user.check_password("Safe-pass-2026!")


def test_registration_rejects_duplicate_email():
    get_user_model().objects.create_user(
        username="existing", name="Существующий", email="same@example.test",
        password="Safe-pass-2026!",
    )
    response = Client().post(
        reverse("accounts:register"),
        user_data(username="second", email="SAME@example.test"),
    )
    assert response.status_code == 200
    assert "уже существует" in response.content.decode().lower()
    assert get_user_model().objects.filter(username="second").count() == 0


def test_login_and_post_logout():
    user = get_user_model().objects.create_user(
        username="login-user", name="Пользователь", email="login@example.test",
        password="Safe-pass-2026!",
    )
    client = Client()
    response = client.post(reverse("accounts:login"), {
        "username": user.username,
        "password": "Safe-pass-2026!",
    })
    assert response.status_code == 302
    assert response.url == reverse("homepage:index")
    assert client.get(reverse("accounts:profile")).status_code == 200
    assert client.get(reverse("accounts:logout")).status_code == 405
    response = client.post(reverse("accounts:logout"))
    assert response.status_code == 302
    assert client.get(reverse("accounts:profile")).status_code == 302


def test_profile_updates_only_name_and_email():
    user = get_user_model().objects.create_user(
        username="profile-user", name="До", email="profile@example.test",
        password="Safe-pass-2026!",
    )
    client = Client()
    client.force_login(user)
    response = client.get(reverse("accounts:profile"))
    assert response.status_code == 200
    assert "username" not in response.context["form"].fields

    response = client.post(reverse("accounts:profile"), {
        "name": "После",
        "email": "updated@example.test",
        "username": "attacker-changed",
    })
    assert response.status_code == 302
    user.refresh_from_db()
    assert user.username == "profile-user"
    assert user.name == "После"
    assert user.email == "updated@example.test"


def test_anonymous_user_cannot_open_profile():
    response = Client().get(reverse("accounts:profile"))
    assert response.status_code == 302
    assert response.url.startswith(reverse("accounts:login"))


def test_password_change_works_for_authenticated_user():
    user = get_user_model().objects.create_user(
        username="password-user", name="Пароль", email="password@example.test",
        password="Old-safe-pass-123!",
    )
    client = Client()
    client.force_login(user)
    response = client.post(reverse("accounts:password_change"), {
        "old_password": "Old-safe-pass-123!",
        "new_password1": "New-safe-pass-456!",
        "new_password2": "New-safe-pass-456!",
    })
    assert response.status_code == 302
    user.refresh_from_db()
    assert user.check_password("New-safe-pass-456!")


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_password_reset_sends_email_with_reset_link():
    get_user_model().objects.create_user(
        username="reset-user", name="Сброс", email="reset@example.test",
        password="Safe-pass-2026!",
    )
    client = Client()
    response = client.post(reverse("accounts:password_reset"), {
        "email": "reset@example.test",
    })
    assert response.status_code == 302
    assert response.url == reverse("accounts:password_reset_done")
    assert len(mail.outbox) == 1
    assert "/account/password-reset/" in mail.outbox[0].body


@override_settings(EMAIL_BACKEND="django.core.mail.backends.filebased.EmailBackend")
def test_password_reset_uses_file_based_email_backend():
    user = get_user_model().objects.create_user(
        username="file-reset-user", name="Файловая почта",
        email="file-reset@example.test", password="Safe-pass-2026!",
    )
    client = Client()
    with tempfile.TemporaryDirectory() as email_dir:
        with override_settings(EMAIL_FILE_PATH=email_dir):
            response = client.post(reverse("accounts:password_reset"), {
                "email": user.email,
            })
        assert response.status_code == 302
        files = list(Path(email_dir).glob("*"))
        assert len(files) == 1
        content = files[0].read_text(encoding="utf-8")
        assert "Файловая почта" in content
        assert "/account/password-reset/" in content


def test_trip_owner_is_set_by_server_and_other_user_gets_404():
    User = get_user_model()
    owner = User.objects.create_user(
        username="trip-owner-a", name="Владелец A", email="a@example.test",
        password="Safe-pass-2026!",
    )
    other = User.objects.create_user(
        username="trip-owner-b", name="Владелец B", email="b@example.test",
        password="Safe-pass-2026!",
    )
    client = Client()
    client.force_login(owner)
    trip = create_trip(owner=owner)

    # Даже если клиент подменит owner в POST, представление использует request.user.
    response = client.post(reverse("trips:create"), {
        "route": trip.route_id,
        "passenger": trip.passenger_id,
        "origin_stop": trip.origin_stop_id,
        "destination_stop": trip.destination_stop_id,
        "trip_date": (timezone.localdate() + timedelta(days=4)).isoformat(),
        "owner": other.pk,
    })
    assert response.status_code == 302
    new_trip = Trip.objects.order_by("-pk").first()
    assert new_trip.owner == owner

    client.force_login(other)
    assert client.get(reverse("trips:detail", args=[trip.pk])).status_code == 404
    assert client.get(reverse("trips:update", args=[trip.pk])).status_code == 404
    assert client.post(reverse("trips:cancel", args=[trip.pk])).status_code == 404


def test_manager_group_permissions_are_created_and_work():
    user = get_user_model().objects.create_user(
        username="manager", name="Менеджер", email="manager@example.test",
        password="Safe-pass-2026!",
    )
    group = Group.objects.get(name="Менеджеры поездок")
    user.groups.add(group)
    user = get_user_model().objects.get(pk=user.pk)
    assert user.has_perm("trips_app.view_trip")
    assert user.has_perm("trips_app.change_trip")
    assert user.has_perm("trips_app.cancel_trip")


def test_manager_can_view_and_cancel_another_users_trip():
    owner = get_user_model().objects.create_user(
        username="owner", name="Владелец", email="owner@example.test",
        password="Safe-pass-2026!",
    )
    manager = get_user_model().objects.create_user(
        username="manager-two", name="Менеджер", email="manager2@example.test",
        password="Safe-pass-2026!",
    )
    manager.groups.add(Group.objects.get(name="Менеджеры поездок"))
    trip = create_trip(owner=owner)

    client = Client()
    client.force_login(manager)
    assert client.get(reverse("trips:detail", args=[trip.pk])).status_code == 200
    assert client.get(reverse("trips:update", args=[trip.pk])).status_code == 200
    response = client.post(reverse("trips:cancel", args=[trip.pk]))
    assert response.status_code == 302
    trip.refresh_from_db()
    assert trip.status == Trip.Status.CANCELLED


def test_management_command_assigns_trip_manager_role():
    user = get_user_model().objects.create_user(
        username="command-manager", name="Менеджер",
        email="command-manager@example.test", password="Safe-pass-2026!",
    )
    call_command("add_trip_manager", user.username)
    user.refresh_from_db()
    assert user.groups.filter(name="Менеджеры поездок").exists()
