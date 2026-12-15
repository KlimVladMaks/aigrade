from rest_framework.routers import DefaultRouter
from .views import LabViewSet, AttemptViewSet

router = DefaultRouter()
router.register(r'labs', LabViewSet, basename='labs')
router.register(r'attempts', AttemptViewSet, basename='attempts')

urlpatterns = router.urls