from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Lab(models.Model):
    """
    Лабораторная работа (настройки сценария защиты).
    """

    title = models.CharField(max_length=255)
    topic = models.TextField()

    # Лимит попыток на студента для этой лабы.
    # None = безлимит
    attempt_limit = models.PositiveIntegerField(null=True, blank=True)

    # Включена ли лаба для прохождения
    is_active = models.BooleanField(default=True)

    # Владелец лабы (преподаватель)
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="labs",
        limit_choices_to={"role": "teacher"},
    )

    created_at = models.DateTimeField(auto_now_add=True)
    #Настройки для генерации вопросов
    system_instruction = models.TextField(
        blank=True,
        help_text="Главная инструкция для ИИ: роль, формат, правила поведения"
    )

    def __str__(self) -> str:
        return self.title


class Attempt(models.Model):
    """
    Попытка прохождения защиты по лабораторной.
    """

    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "В процессе"
        FINISHED = "finished", "Завершена"
        CANCELLED = "cancelled", "Отменена"

    class Stage(models.TextChoices):
        WAIT_ANSWER = "wait_answer", "Ожидание ответа"
        FINAL = "final", "Финал"
        DONE = "done", "Завершено"

    lab = models.ForeignKey(Lab, on_delete=models.CASCADE, related_name="attempts")

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="attempts",
        limit_choices_to={"role": "student"},
    )

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.IN_PROGRESS)
    stage = models.CharField(max_length=20, choices=Stage.choices, default=Stage.WAIT_ANSWER)


    # Итоги по баллам (чтобы быстро показывать/фильтровать, а не суммировать каждый раз)
    total_score_auto = models.IntegerField(default=0)
    total_score_final = models.IntegerField(default=0)

    # Итоговый текст/резюме (можно заменить на JSONField позже)
    final_summary = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    # Soft delete: мы не удаляем попытки физически (важно для аудита)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["lab", "student"]),
            models.Index(fields=["status"]),
            models.Index(fields=["deleted_at"]),
        ]

    def soft_delete(self):
        self.deleted_at = timezone.now()
        self.save(update_fields=["deleted_at"])

    def mark_finished(self):
        self.status = self.Status.FINISHED
        self.stage = self.Stage.DONE
        self.finished_at = timezone.now()
        self.save(update_fields=["status", "stage", "finished_at"])

    def __str__(self) -> str:
        return f"Attempt #{self.id} ({self.lab.title})"


class AttemptQuestion(models.Model):
    """
    Один вопрос внутри попытки: вопрос, ответ, автооценка, правка преподавателя.
    """

    attempt = models.ForeignKey(Attempt, on_delete=models.CASCADE, related_name="questions")

    # Номер вопроса в попытке: 1..questions_count
    index = models.PositiveIntegerField()

    question_text = models.TextField()
    answer_text = models.TextField(blank=True)

    # Полный JSON от модели (причины, ключевые пункты и т.д.)
    evaluation_json = models.JSONField(null=True, blank=True)

    # Автобалл 0..2
    auto_score = models.IntegerField(null=True, blank=True)

    # Если преподаватель исправил — хранится здесь
    teacher_score = models.IntegerField(null=True, blank=True)
    teacher_comment = models.TextField(blank=True)

    scored_by_teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="manual_scores",
        limit_choices_to={"role": "teacher"},
    )
    scored_by_teacher_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["attempt", "index"], name="uq_attempt_question_index"),
            models.CheckConstraint(
                condition=Q(auto_score__isnull=True) | (Q(auto_score__gte=0) & Q(auto_score__lte=2)),
                name="ck_auto_score_0_2_or_null",
            ),
            models.CheckConstraint(
                condition=Q(teacher_score__isnull=True) | (Q(teacher_score__gte=0) & Q(teacher_score__lte=2)),
                name="ck_teacher_score_0_2_or_null",
            ),
        ]

    @property
    def final_score(self):
        return self.teacher_score if self.teacher_score is not None else self.auto_score

    def __str__(self) -> str:
        return f"Attempt #{self.attempt_id} Q{self.index}"


class AttemptAllowance(models.Model):
    """
    Дополнительные попытки, выданные преподавателем конкретному студенту на конкретную лабу.
    """

    lab = models.ForeignKey(Lab, on_delete=models.CASCADE, related_name="allowances")

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="attempt_allowances",
        limit_choices_to={"role": "student"},
    )

    extra_attempts = models.PositiveIntegerField(default=1)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="issued_allowances",
        limit_choices_to={"role": "teacher"},
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["lab", "student"]),
        ]

    def __str__(self) -> str:
        return f"{self.student_id} +{self.extra_attempts} for lab {self.lab_id}"
