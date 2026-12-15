<template>
  <v-container style="max-width: 980px;">
    <v-card class="mb-4">
      <v-card-title class="d-flex align-center justify-space-between">
        <span>Попытка</span>
        <div class="d-flex ga-2">
          <v-btn variant="text" @click="goBackToAttempts">Назад к попыткам</v-btn>
          <v-btn variant="text" @click="goToLabs">К лабам</v-btn>
        </div>
      </v-card-title>
      <v-card-text v-if="attempt">
        <div><b>Лаба:</b> {{ attempt.lab_title }} (id={{ attempt.lab }})</div>
        <div><b>Студент:</b> {{ attempt.student_fio }} (ИСУ: {{ attempt.student_isu }})</div>
        <div><b>Статус:</b> {{ attempt.status }} · <b>Stage:</b> {{ attempt.stage }}</div>
        <div class="mt-2"><b>Auto:</b> {{ attempt.total_score_auto }} · <b>Final:</b> {{ attempt.total_score_final }}</div>
        <div class="mt-2" v-if="attempt.final_summary">
          <b>Итог:</b> {{ attempt.final_summary }}
        </div>
      </v-card-text>

      <v-card-text v-else>
        <v-alert v-if="error" type="error">{{ error }}</v-alert>
      </v-card-text>
    </v-card>

    <v-card v-for="q in questions" :key="q.id" class="mb-4">
      <v-card-title>Вопрос {{ q.index }}</v-card-title>
      <v-card-text>
        <div><b>Вопрос:</b> {{ q.question_text }}</div>
        <div class="mt-2"><b>Ответ:</b> {{ q.answer_text || '—' }}</div>

        <v-divider class="my-3" />

        <div class="mb-2">
          <b>Auto score:</b> {{ q.auto_score ?? '—' }}
          <span class="mx-2">|</span>
          <b>Teacher score:</b> {{ q.teacher_score ?? '—' }}
          <span class="mx-2">|</span>
          <b>Final:</b> {{ q.final_score ?? '—' }}
        </div>

        <div class="text-caption" v-if="q.evaluation_json?.feedback">
          <b>ИИ:</b> {{ q.evaluation_json.feedback }}
        </div>

        <v-divider class="my-3" />

        <v-row>
          <v-col cols="12" md="3">
            <v-select
              v-model="edit[q.id].teacher_score"
              :items="[0,1,2]"
              label="Баллы (0–2)"
              density="comfortable"
            />
          </v-col>
          <v-col cols="12" md="9">
            <v-text-field
              v-model="edit[q.id].teacher_comment"
              label="Комментарий"
              density="comfortable"
            />
          </v-col>
        </v-row>

        <v-card-actions>
          <v-btn color="primary" :loading="savingId === q.id" @click="saveScore(q.id)">
            Сохранить
          </v-btn>
          <v-btn variant="tonal" :loading="savingId === q.id" @click="clearScore(q.id)">
            Сбросить на auto
          </v-btn>
        </v-card-actions>

        <v-alert v-if="msgByQ[q.id]" type="success" class="mt-2">
          {{ msgByQ[q.id] }}
        </v-alert>
      </v-card-text>
    </v-card>
  </v-container>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http from '../api/http'

const route = useRoute()
const router = useRouter()
const id = computed(() => route.params.id)

const attempt = ref(null)
const questions = ref([])
const error = ref('')
const savingId = ref(null)

const edit = reactive({})
const msgByQ = reactive({})

function ensureEditState(q) {
  if (!edit[q.id]) {
    edit[q.id] = {
      teacher_score: q.teacher_score ?? q.auto_score ?? 0,
      teacher_comment: q.teacher_comment ?? '',
    }
  }
}

async function loadAttempt() {
  error.value = ''
  try {
    const res = await http.get(`/api/teacher/attempts/${id.value}/`)
    attempt.value = res.data
    questions.value = res.data.questions || []
    for (const q of questions.value) {
      ensureEditState(q)
    }
  } catch (e) {
    error.value = e?.response?.data?.detail || 'Не удалось загрузить попытку'
  }
}

async function saveScore(questionId) {
  savingId.value = questionId
  msgByQ[questionId] = ''
  try {
    const payload = {
      teacher_score: edit[questionId].teacher_score,
      teacher_comment: edit[questionId].teacher_comment,
    }
    const res = await http.patch(`/api/teacher/questions/${questionId}/score/`, payload)

    msgByQ[questionId] = 'Сохранено'
    // обновим данные попытки/вопросов (чтобы итог пересчитался)
    await loadAttempt()
  } catch (e) {
    msgByQ[questionId] = e?.response?.data?.detail || 'Ошибка сохранения'
  } finally {
    savingId.value = null
  }
}

async function clearScore(questionId) {
  savingId.value = questionId
  msgByQ[questionId] = ''
  try {
    await http.patch(`/api/teacher/questions/${questionId}/clear_score/`)
    msgByQ[questionId] = 'Сброшено на auto'
    await loadAttempt()
  } catch (e) {
    msgByQ[questionId] = e?.response?.data?.detail || 'Ошибка'
  } finally {
    savingId.value = null
  }
}

function goBackToAttempts() {
  const queryLabId = route.query.lab
  const labId = attempt.value?.lab ?? queryLabId
  if (labId != null && labId !== '') {
    router.push(`/teacher/labs/${labId}/attempts`)
    return
  }
  router.push('/teacher/labs')
}

function goToLabs() {
  router.push('/teacher/labs')
}

onMounted(loadAttempt)
</script>
