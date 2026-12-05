"""Представления поездок с проверкой авторизации и владельца записи."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import TripFilterForm, TripForm
from .models import Trip


def _with_price(queryset):
    return queryset.select_related(
        "route", "passenger", "origin_stop", "destination_stop", "owner"
    ).annotate(
        route_number=F("route__number"),
        transport_type=F("route__transport_type"),
        base_price=F("route__base_price"),
        passenger_name=F("passenger__name"),
        origin=F("origin_stop__name"),
        destination=F("destination_stop__name"),
    )


def _can_view_all(user):
    return user.has_perm("trips_app.view_trip")


def _can_change_all(user):
    return user.has_perm("trips_app.change_trip")


def _can_cancel_all(user):
    return user.has_perm("trips_app.cancel_trip")


def _visible_trips(user):
    """Менеджер с view_trip видит все записи; остальные — только свои."""
    queryset = Trip.objects.all()
    if not _can_view_all(user):
        queryset = queryset.filter(owner=user)
    return queryset


@login_required
def trips_list(request):
    """Показывает поездки текущего пользователя или все поездки менеджеру."""
    filter_data = request.GET if request.GET else {
        "status": "active",
        "sort": "date",
    }
    form = TripFilterForm(filter_data)
    form_is_valid = form.is_valid()
    filters = form.cleaned_data if form_is_valid else {}

    status = filters.get("status") or "active"
    query = (filters.get("q") or "").strip()
    selected_date = filters.get("date")
    sort = filters.get("sort") or "date"

    trips = _visible_trips(request.user)
    if status != "all":
        trips = trips.filter(status=status)
    if query:
        trips = trips.filter(
            Q(route__number__icontains=query)
            | Q(passenger__name__icontains=query)
            | Q(origin_stop__name__icontains=query)
            | Q(destination_stop__name__icontains=query)
        )
    if selected_date:
        trips = trips.filter(trip_date=selected_date)

    sort_map = {
        "date": "-trip_date",
        "date_asc": "trip_date",
        "route": "route__number",
        "passenger": "passenger__name",
    }
    trips = _with_price(trips.order_by(sort_map[sort], "-pk"))
    counts = trips.aggregate(
        total=Count("pk"),
        active=Count("pk", filter=Q(status=Trip.Status.ACTIVE)),
        cancelled=Count("pk", filter=Q(status=Trip.Status.CANCELLED)),
        completed=Count("pk", filter=Q(status=Trip.Status.COMPLETED)),
    )
    page_obj = Paginator(trips, 10).get_page(request.GET.get("page"))
    return render(request, "trips_app/list.html", {
        "trips": page_obj.object_list,
        "page_obj": page_obj,
        "stats": counts,
        "status": status,
        "query": query,
        "selected_date": selected_date.isoformat() if selected_date else "",
        "sort": sort,
        "form": form,
        "is_trip_manager": _can_view_all(request.user),
    })


@login_required
def trip_detail(request, trip_id):
    """Открывает только собственную поездку или любую поездку менеджеру."""
    trip = get_object_or_404(_with_price(_visible_trips(request.user)), pk=trip_id)
    can_change = trip.status == Trip.Status.ACTIVE and (
        trip.owner_id == request.user.pk or _can_change_all(request.user)
    )
    can_cancel = trip.status == Trip.Status.ACTIVE and (
        trip.owner_id == request.user.pk or _can_cancel_all(request.user)
    )
    return render(request, "trips_app/detail.html", {
        "trip": trip,
        "can_change": can_change,
        "can_cancel": can_cancel,
    })


@login_required
def trip_create(request):
    """Создаёт поездку, назначая владельца только на стороне сервера."""
    if request.method == "POST":
        form = TripForm(request.POST)
        if form.is_valid():
            route = form.cleaned_data["route"]
            trip_date = form.cleaned_data["trip_date"]
            route_is_busy = Trip.objects.active().filter(
                route=route,
                trip_date=trip_date,
            ).exists()
            if route_is_busy:
                form.add_error(
                    None,
                    "На выбранную дату уже существует активная поездка по этому маршруту.",
                )
            else:
                trip = form.save(commit=False)
                trip.owner = request.user
                trip.save()
                messages.success(request, "Поездка успешно создана.")
                return redirect("trips:detail", trip_id=trip.pk)
    else:
        form = TripForm(initial={"trip_date": timezone.localdate()})

    return render(request, "trips_app/trip_form.html", {
        "form": form,
        "trip": None,
    })


@login_required
def trip_update(request, trip_id):
    """Редактирует активную собственную поездку или любую для change_trip."""
    trips = Trip.objects.active()
    if not _can_change_all(request.user):
        trips = trips.filter(owner=request.user)
    trip = get_object_or_404(trips, pk=trip_id)

    if request.method == "POST":
        form = TripForm(request.POST, instance=trip)
        if form.is_valid():
            route = form.cleaned_data["route"]
            trip_date = form.cleaned_data["trip_date"]
            route_is_busy = Trip.objects.active().filter(
                route=route,
                trip_date=trip_date,
            ).exclude(pk=trip.pk).exists()
            if route_is_busy:
                form.add_error(
                    None,
                    "На выбранную дату уже существует другая активная поездка по этому маршруту.",
                )
            else:
                form.save()
                messages.success(request, "Изменения поездки сохранены.")
                return redirect("trips:detail", trip_id=trip.pk)
    else:
        form = TripForm(instance=trip)

    return render(request, "trips_app/trip_form.html", {
        "form": form,
        "trip": trip,
    })


@login_required
@require_POST
def trip_cancel(request, trip_id):
    """Отменяет собственную поездку или любую для cancel_trip без удаления."""
    trips = Trip.objects.active()
    if not _can_cancel_all(request.user):
        trips = trips.filter(owner=request.user)
    trip = get_object_or_404(trips, pk=trip_id)
    trip.cancel()
    messages.success(request, "Поездка отменена. Запись сохранена в истории.")
    return redirect("trips:list")
