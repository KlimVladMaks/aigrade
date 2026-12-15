import re

from rest_framework import status
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response

from .models import User


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        u = request.user
        return Response({
            "id": u.id,
            "username": u.username,  # это ИСУ
            "role": u.role,
            "first_name": u.first_name,
            "last_name": u.last_name,
            "middle_name": u.middle_name,
        })


class RegisterStudentView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        first_name = str(request.data.get("first_name", "")).strip()
        last_name = str(request.data.get("last_name", "")).strip()
        middle_name = str(request.data.get("middle_name", "")).strip()
        username = str(request.data.get("username", "")).strip()
        password = str(request.data.get("password", ""))

        if not first_name or not last_name or not middle_name or not username or not password:
            return Response(
                {"detail": "Заполните имя, фамилию, отчество, ИСУ и пароль."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not re.fullmatch(r"\d{6}", username):
            return Response(
                {"detail": "ИСУ должен быть 6-значным числом."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if User.objects.filter(username=username).exists():
            return Response(
                {"detail": "Пользователь с таким ИСУ уже существует."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = User(
            username=username,
            first_name=first_name,
            last_name=last_name,
            middle_name=middle_name,
            role=User.Role.STUDENT,
        )
        user.set_password(password)
        user.save()

        return Response(
            {
                "id": user.id,
                "username": user.username,
                "role": user.role,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "middle_name": user.middle_name,
            },
            status=status.HTTP_201_CREATED,
        )
