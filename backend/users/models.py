from django.contrib.auth.models import AbstractUser
from django.db import models
from django.core.validators import RegexValidator

isu_validator = RegexValidator(r'^\d{6}$', 'ИСУ должен быть 6-значным числом')

class User(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = 'student', 'Студент'
        TEACHER = 'teacher', 'Преподаватель'
    
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT)
    username = models.CharField(max_length=6, unique=True, validators=[isu_validator])
    middle_name = models.CharField(max_length=150, blank=True)

    USERNAME_FIELD = 'username'
    REQUIRED_FIELDS = []  # username - единственное обязательное поле, и оно же USERNAME_FIELD, так что оставляем REQUIRED_FIELDS пустым




