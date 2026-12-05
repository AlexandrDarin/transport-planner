def account_context(request):
    """Общие признаки роли пользователя для навигации и шаблонов."""
    user = request.user
    return {
        "is_trip_manager": (
            user.is_authenticated
            and user.has_perm("trips_app.change_trip")
        ),
    }
