from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .llm.yandex_client import YandexGPT
from .models import Lab, Attempt, AttemptQuestion, AttemptAllowance
from .serializers import LabListSerializer, AttemptSerializer, AttemptSubmitAnswersSerializer
from .permissions import IsStudent

yagpt = YandexGPT()

def effective_attempt_limit(lab: Lab, student) -> int | None:
    """
    Вычисляет эффективный лимит попыток для студента по лабе, учитывая как глобальный лимит лабы, так и индивидуальные разрешения.
    """
    if lab.attempt_limit is None:
        return None
    extra = (
        AttemptAllowance.objects.filter(lab=lab, student=student)
        .aggregate(s=Sum("extra_attempts"))
        .get("s") or 0
    )
    return lab.attempt_limit + extra

def count_student_attempts(lab: Lab, student) -> int:
    '''Считает количество попыток студента по лабе, исключая отменённые и удалённые.'''
    
    return Attempt.objects.filter(lab=lab, student=student, deleted_at__isnull=True).exclude(status=Attempt.Status.CANCELLED).count()


class LabViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Lab.objects.filter(is_active=True).select_related('teacher')
    serializer_class = LabListSerializer
    permission_classes = [IsAuthenticated, IsStudent]

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, IsStudent])
    def start(self, request, pk=None):
        lab = self.get_object()
        student = request.user

        if Attempt.objects.filter(lab=lab, student=student, status=Attempt.Status.IN_PROGRESS, deleted_at__isnull=True).exists():
            return Response({"detail": "У вас уже есть незавершённая попытка для этой лабораторной работы."}, status=status.HTTP_409_CONFLICT)
        
        limit = effective_attempt_limit(lab, student)
        used = count_student_attempts(lab, student)
        
        if limit is not None and used >= limit:
            return Response(
                {"detail": f"Лимит попыток исчерпан(Использовано {used} из {limit})"}, 
                status=status.HTTP_403_FORBIDDEN,
            )
       
        # создаём новую попытку

        attempt = Attempt.objects.create(
            lab=lab,
            student=student,
            status=Attempt.Status.IN_PROGRESS,
            stage=Attempt.Stage.WAIT_ANSWER,
        )

        prompt = (lab.system_instruction or "").strip()

        messages = [
            {"role": "system", "text": prompt},
            {"role": "user", "text": """
        Сгенерируй ДВА разных вопроса по теме лабораторной(попробуй придумать вопросов 20 и выбери из них случайные ДВА).
        Вопросы должны быть разными (не повторять друг друга).
        Верни ТОЛЬКО JSON, без пояснений, без markdown и без ```. Формат JSON должен быть строго таким:
        {"q1":"...","q2":"..."}
        """.strip()}
        ]

        data = yagpt.ask_json(messages, temperature=0.6, max_tokens=600)

        q1 = (data.get("q1") or "").strip()
        q2 = (data.get("q2") or "").strip()

        if not q1 or not q2:
            return Response(
                {"detail": "ИИ вернул неожиданный формат", "raw": data.get("raw", data)},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        AttemptQuestion.objects.create(attempt=attempt, index=1, question_text=q1)
        AttemptQuestion.objects.create(attempt=attempt, index=2, question_text=q2)

        return Response(
            {
                "attempt": AttemptSerializer(attempt).data,
                "questions": {"q1": q1, "q2": q2},
                "message": "Ответьте на два вопроса (два отдельных поля).",
            },
            status=status.HTTP_201_CREATED,
        )
    
class AttemptViewSet(viewsets.GenericViewSet):
    '''Вьюсет для управления попытками. Здесь студент может отправлять ответы по своим попыткам.'''
    queryset = Attempt.objects.select_related("lab", "student").prefetch_related("questions")
    serializer_class = AttemptSerializer
    permission_classes = [IsAuthenticated, IsStudent]

    def get_queryset(self):
        # студент видит только свои попытки и только не удалённые
        return super().get_queryset().filter(student=self.request.user, deleted_at__isnull=True)
    
    
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def submit(self, request, pk=None):
        attempt = self.get_object()
        ser = AttemptSubmitAnswersSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        if attempt.status != Attempt.Status.IN_PROGRESS:
            return Response({"detail": "Попытка уже завершена/отменена."}, status=400)

        if attempt.stage != Attempt.Stage.WAIT_ANSWER:
            return Response({"detail": f"Нельзя отправлять ответы на стадии {attempt.stage}."}, status=400)

        try:
            q1 = attempt.questions.get(index=1)
            q2 = attempt.questions.get(index=2)
        except AttemptQuestion.DoesNotExist:
            return Response({"detail": "Вопросы не найдены. Начните попытку заново."}, status=400)

        a1 = ser.validated_data["answer1"]
        a2 = ser.validated_data["answer2"]

        q1.answer_text = a1
        q2.answer_text = a2
        q1.save(update_fields=["answer_text"])
        q2.save(update_fields=["answer_text"])

        prompt = (attempt.lab.system_instruction or "").strip()

        messages = [
            {"role": "system", "text": prompt},
            {"role": "user", "text": f"""
    Оцени ответы студента на ДВА вопроса по шкале 0–2.

    Верни ТОЛЬКО JSON, без пояснений, без markdown и без ```. Формат JSON должен быть строго таким:
    {{
    "score1": 0|1|2,
    "feedback1": "...",
    "score2": 0|1|2,
    "feedback2": "...",
    "summary": "краткое резюме",
    "recommendations": ["...", "...", "..."]
    }}

    Вопрос 1: {q1.question_text}
    Ответ 1: {a1}

    Вопрос 2: {q2.question_text}
    Ответ 2: {a2}
    """.strip()}
        ]

        data = yagpt.ask_json(messages, temperature=0.3, max_tokens=800)
        if data.get("_error") == "non_json":
            return Response(
                {
                    "detail": "ИИ вернул неожиданный формат при оценивании", "raw": data.get("raw")
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )

        def norm_score(x):
            return x if x in (0, 1, 2) else 0

        score1 = norm_score(data.get("score1"))
        score2 = norm_score(data.get("score2"))

        q1.auto_score = score1
        q1.evaluation_json = {"score": score1, "feedback": data.get("feedback1", ""), "raw": data}
        q1.save(update_fields=["auto_score", "evaluation_json"])

        q2.auto_score = score2
        q2.evaluation_json = {"score": score2, "feedback": data.get("feedback2", ""), "raw": data}
        q2.save(update_fields=["auto_score", "evaluation_json"])

        attempt.total_score_auto = score1 + score2
        attempt.total_score_final = score1 + score2
        attempt.final_summary = data.get("summary", "")
        attempt.stage = Attempt.Stage.DONE
        attempt.status = Attempt.Status.FINISHED
        attempt.finished_at = timezone.now()
        attempt.save(
            update_fields=[
                "total_score_auto",
                "total_score_final",
                "final_summary",
                "stage",
                "status",
                "finished_at",
            ]
        )

        return Response(
            {
                "attempt": AttemptSerializer(attempt).data,
                "result": {
                    "score1": score1,
                    "score2": score2,
                    "total": score1 + score2,
                    "summary": data.get("summary", ""),
                    "recommendations": data.get("recommendations", []),
                },
                "message": "Проверка ИИ завершена. Попытка завершена.",
            },
            status=status.HTTP_200_OK,
    )
    
