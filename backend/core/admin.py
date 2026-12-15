from django.contrib import admin
from .models import Lab, Attempt, AttemptQuestion, AttemptAllowance
from django.utils import timezone

class AttemptQuestionInline(admin.TabularInline):
    model = AttemptQuestion
    extra = 0
    fields = (
        "index",
        "question_text",
        "answer_text",
        "auto_score",
        "teacher_score",
        "teacher_comment",
        "scored_by_teacher",
        "scored_by_teacher_at",
        "created_at",
    )
    readonly_fields = ("created_at",)


@admin.register(Lab)
class LabAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "teacher", "attempt_limit", "is_active", "created_at")
    list_filter = ("is_active", "teacher")
    search_fields = ("title", "topic", "teacher__username")
    ordering = ("-created_at",)


@admin.register(Attempt)
class AttemptAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "lab",
        "student",
        "status",
        "stage",
        "total_score_auto",
        "total_score_final",
        "created_at",
        "finished_at",
        "deleted_at",
    )
    list_filter = ("status", "stage", "lab")
    search_fields = ("student__username", "lab__title")
    ordering = ("-created_at",)
    inlines = [AttemptQuestionInline]

    actions = ["soft_delete_attempts", "restore_attempts"]

    @admin.action(description="Soft delete (пометить удалёнными)")
    def soft_delete_attempts(self, request, queryset):
        queryset.update(deleted_at=timezone.now())

    @admin.action(description="Restore (снять пометку deleted_at)")
    def restore_attempts(self, request, queryset):
        queryset.update(deleted_at=None)


@admin.register(AttemptQuestion)
class AttemptQuestionAdmin(admin.ModelAdmin):
    list_display = ("id", "attempt", "index", "auto_score", "teacher_score", "created_at")
    list_filter = ("index",)
    search_fields = ("attempt__student__username", "question_text", "answer_text")
    ordering = ("-created_at",)


@admin.register(AttemptAllowance)
class AttemptAllowanceAdmin(admin.ModelAdmin):
    list_display = ("id", "lab", "student", "extra_attempts", "created_by", "created_at")
    list_filter = ("lab", "created_by")
    search_fields = ("student__username", "lab__title", "created_by__username")
    ordering = ("-created_at",)
