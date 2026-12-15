from rest_framework.routers import DefaultRouter
from .teacher_views import TeacherLabViewSet, TeacherAttemptViewSet, TeacherQuestionViewSet


router = DefaultRouter()

router.register(r'labs', TeacherLabViewSet, basename='teacher-labs')
router.register(r'attempts', TeacherAttemptViewSet, basename='teacher-attempts')
router.register(r'questions', TeacherQuestionViewSet, basename='teacher-questions')

urlpatterns = router.urls
