from django.db import transaction
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .models import Lab, Attempt, AttemptQuestion, AttemptAllowance
from .permissions import IsTeacher
from .teacher_serializers import (
    TeacherLabSerializer,
    TeacherAttemptListSerializer,
    TeacherAttemptDetailSerializer,
    TeacherQuestionScoreUpdateSerializer,
    TeacherAttemptQuestionSerializer,
    TeacherAllowanceCreateSerializer,
)


def recalc_attempt_total_score_final(attempt: Attempt) -> int:
    """Пересчитываем итоговый балл попытки с учетом teacher_score (если есть)"""
    total = 0
    for q in attempt.questions.all():
        fs = q.final_score
        if fs is not None:
            total += int(fs)
    attempt.total_score_final = total
    attempt.save(update_fields=["total_score_final"])
    return total


class TeacherLabViewSet(viewsets.ModelViewSet):
    """
    CRUD по лабам преподавателя + просмотр попыток по лабе.
    """
    serializer_class = TeacherLabSerializer
    permission_classes = [IsAuthenticated, IsTeacher]

    def get_queryset(self):
        # ВАЖНО: преподаватель видит только свои лабы
        return Lab.objects.filter(teacher=self.request.user).order_by("-created_at")

    def perform_create(self, serializer):
        # teacher проставляем автоматически, не принимаем с фронта
        serializer.save(teacher=self.request.user)

    @action(detail=True, methods=["get"])
    def attempts(self, request, pk=None):
        """
        GET api/teacher/labs/{lab_id}/attempts/
        """
        lab = self.get_object()  # уже "своя" лаба благодаря get_queryset
        qs = (
            Attempt.objects.filter(lab=lab)
            .select_related("student", "lab")
            .prefetch_related("questions")
            .order_by("-created_at")
        )

        include_deleted = request.query_params.get("include_deleted") == "1"
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)

        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = TeacherAttemptListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = TeacherAttemptListSerializer(qs, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=["post"])
    def allowances(self, request, pk=None):
        '''POST api/teacher/labs/{lab_id}/allowances/
        {
            "student": username,
            "extra_attempts": 1
        }
        '''
        lab = self.get_object()

        if lab.attempt_limit is None:
            return Response(
                {"detail": "Для этой лабораторной безлимитные попытки, выдача доп. попыток не требуется."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        ser = TeacherAllowanceCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        allowance = AttemptAllowance.objects.create(
            lab=lab,
            student=ser.validated_data["student"],
            extra_attempts=ser.validated_data["extra_attempts"],
            created_by=request.user,
        )  
        return Response({"id": allowance.id}, status=status.HTTP_201_CREATED) 



class TeacherAttemptViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Детали попытки (и потенциально list, если нужно).
    ВАЖНО: только попытки лаб текущего преподавателя.
    """
    serializer_class = TeacherAttemptDetailSerializer
    permission_classes = [IsAuthenticated, IsTeacher]

    def get_queryset(self):
        return (
            Attempt.objects.filter(lab__teacher=self.request.user)
            .select_related("student", "lab")
            .prefetch_related("questions")
            .order_by("-created_at")
        )


class TeacherQuestionViewSet(viewsets.GenericViewSet):
    """
    Правка баллов по вопросам.
    ВАЖНО: только вопросы попыток лаб текущего преподавателя.
    """
    permission_classes = [IsAuthenticated, IsTeacher]
    serializer_class = TeacherAttemptQuestionSerializer

    def get_queryset(self):
        return (
            AttemptQuestion.objects.filter(attempt__lab__teacher=self.request.user)
            .select_related("attempt", "attempt__lab", "attempt__student")
        )

    def retrieve(self, request, pk=None):
        q = self.get_object()
        return Response(TeacherAttemptQuestionSerializer(q).data)

    @action(detail=True, methods=["patch"])
    @transaction.atomic
    def score(self, request, pk=None):
        """
        PATCH api/teacher/questions/{question_id}/score/
        {
            "teacher_score": 0..2,
            "teacher_comment": "..."
        }
        """
        q = self.get_object()
        ser = TeacherQuestionScoreUpdateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        q.teacher_score = ser.validated_data["teacher_score"]
        q.teacher_comment = ser.validated_data.get("teacher_comment", "")
        q.scored_by_teacher = request.user
        q.scored_by_teacher_at = timezone.now()
        q.save(
            update_fields=[
                "teacher_score",
                "teacher_comment",
                "scored_by_teacher",
                "scored_by_teacher_at",
            ]
        )

        total = recalc_attempt_total_score_final(q.attempt)

        return Response(
            {
                "question": TeacherAttemptQuestionSerializer(q).data,
                "attempt_total_score_final": total,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["patch"])
    @transaction.atomic
    def clear_score(self, request, pk=None):
        """
        PATCH api/teacher/questions/{question_id}/clear_score/
        Снимаем правку преподавателя, возвращая оценку к автооценке.
        """
        q = self.get_object()
        q.teacher_score = None
        q.teacher_comment = ""
        q.scored_by_teacher = None
        q.scored_by_teacher_at = None
        q.save(
            update_fields=[
                "teacher_score",
                "teacher_comment",
                "scored_by_teacher",
                "scored_by_teacher_at",
            ]
        )

        total = recalc_attempt_total_score_final(q.attempt)
        return Response(
            {
                "question": TeacherAttemptQuestionSerializer(q).data,
                "attempt_total_score_final": total,
            },
            status=status.HTTP_200_OK,
        )
        



