from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Учётная запись сайта, отделённая от доменной модели пассажира."""

    name = models.CharField(
        "Имя для отображения",
        max_length=150,
    )
    email = models.EmailField("Электронная почта", unique=True)

    REQUIRED_FIELDS = ["email", "name"]

    class Meta:
        verbose_name = "пользователь"
        verbose_name_plural = "Пользователи сайта"

    def __str__(self):
        return self.name or self.username
