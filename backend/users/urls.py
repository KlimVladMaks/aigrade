from django.urls import path
from .views import MeView, RegisterStudentView

urlpatterns = [
    path("me/", MeView.as_view(), name="me"),
    path("register/", RegisterStudentView.as_view(), name="register"),
]
