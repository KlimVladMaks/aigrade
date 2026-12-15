from django.db.models import Sum
from rest_framework import serializers

from .models import Lab, Attempt, AttemptQuestion, AttemptAllowance

class LabListSerializer(serializers.ModelSerializer):
    teacher_isu = serializers.CharField(source="teacher.username", read_only=True)
    remaining_attempts = serializers.SerializerMethodField()

    def get_remaining_attempts(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None)

        if not user or not user.is_authenticated or obj.attempt_limit is None:
            return None

        extra_attempts = (
            AttemptAllowance.objects.filter(lab=obj, student=user)
            .aggregate(s=Sum("extra_attempts"))
            .get("s")
            or 0
        )
        effective_limit = obj.attempt_limit + extra_attempts

        used_attempts = (
            Attempt.objects.filter(lab=obj, student=user, deleted_at__isnull=True)
            .exclude(status=Attempt.Status.CANCELLED)
            .count()
        )
        return max(effective_limit - used_attempts, 0)

    class Meta:
        model = Lab
        fields = ("id", "title", "topic", "attempt_limit", "remaining_attempts", "is_active", "teacher_isu")

class AttemptSerializer(serializers.ModelSerializer):
    lab_title = serializers.CharField(source="lab.title", read_only=True)
    class Meta:
        model = Attempt
        fields = (
            "id",
            "lab",
            "lab_title",
            "status",
            "stage",
            "total_score_auto",
            "total_score_final",
            "final_summary",
            "created_at",
            "finished_at",
        )
        read_only_fields = fields

class AttemptSubmitAnswersSerializer(serializers.Serializer):
    answer1 = serializers.CharField(allow_blank=False, max_length=4000)
    answer2 = serializers.CharField(allow_blank=False, max_length=4000)
