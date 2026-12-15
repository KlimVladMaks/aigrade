from rest_framework import serializers
from .models import Lab, Attempt, AttemptQuestion, AttemptAllowance
from django.contrib.auth import get_user_model


class TeacherLabSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lab
        fields = (
            "id",
            "title",
            "topic",
            "system_instruction",
            "attempt_limit",
            "is_active",
            "created_at",
        )
        read_only_fields = ("id", "created_at")


class TeacherAttemptListSerializer(serializers.ModelSerializer):
    student_isu = serializers.CharField(source="student.username", read_only=True)
    student_fio = serializers.SerializerMethodField()

    def get_student_fio(self, obj):
        parts = [obj.student.last_name, obj.student.first_name, obj.student.middle_name]
        fio = " ".join([p for p in parts if p]).strip()
        return fio or obj.student.username

    class Meta:
        model = Attempt
        fields = (
            "id",
            "lab",
            "student_isu",
            "student_fio",
            "status",
            "stage",
            "total_score_auto",
            "total_score_final",
            "created_at",
            "finished_at",
        )


class TeacherAttemptQuestionSerializer(serializers.ModelSerializer):
    final_score = serializers.SerializerMethodField()
    scored_by_teacher_isu = serializers.CharField(source="scored_by_teacher.username", read_only=True)

    class Meta:
        model = AttemptQuestion
        fields = (
            "id",
            "attempt",
            "index",
            "question_text",
            "answer_text",
            "evaluation_json",
            "auto_score",
            "teacher_score",
            "teacher_comment",
            "final_score",
            "scored_by_teacher_isu",
            "scored_by_teacher_at",
            "created_at",
        )

    def get_final_score(self, obj):
        return obj.final_score


class TeacherAttemptDetailSerializer(serializers.ModelSerializer):
    student_isu = serializers.CharField(source="student.username", read_only=True)
    student_fio = serializers.SerializerMethodField()
    lab_title = serializers.CharField(source="lab.title", read_only=True)
    questions = TeacherAttemptQuestionSerializer(many=True, read_only=True)

    def get_student_fio(self, obj):
        parts = [obj.student.last_name, obj.student.first_name, obj.student.middle_name]
        fio = " ".join([p for p in parts if p]).strip()
        return fio or obj.student.username

    class Meta:
        model = Attempt
        fields = (
            "id",
            "lab",
            "lab_title",
            "student_isu",
            "student_fio",
            "status",
            "stage",
            "total_score_auto",
            "total_score_final",
            "final_summary",
            "created_at",
            "finished_at",
            "deleted_at",
            "questions",
        )


class TeacherQuestionScoreUpdateSerializer(serializers.Serializer):
    teacher_score = serializers.IntegerField(min_value=0, max_value=2, required=True)
    teacher_comment = serializers.CharField(required=False, allow_blank=True, max_length=2000)



class TeacherAllowanceCreateSerializer(serializers.Serializer):
    student_isu = serializers.SlugRelatedField(
        source="student",
        slug_field="username",
        queryset=get_user_model().objects.filter(role="student"),
    )
    extra_attempts = serializers.IntegerField(min_value=1)


    
