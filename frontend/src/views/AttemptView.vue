<template>
  <v-container style="max-width: 900px;">
    <v-card class="mb-4">
      <v-card-title>Попытка #{{ id }}</v-card-title>
      <v-card-text>
        <div v-if="q1"><b>Вопрос 1:</b> {{ q1 }}</div>
        <div v-if="q2" class="mt-3"><b>Вопрос 2:</b> {{ q2 }}</div>
      </v-card-text>
    </v-card>

    <v-card v-if="!submitted">
      <v-card-title>Ответы</v-card-title>
      <v-card-text>
        <v-textarea v-model="answer1" label="Ответ 1" rows="4" />
        <v-textarea v-model="answer2" label="Ответ 2" rows="4" />
        <v-alert v-if="error" type="error" class="mt-2">{{ error }}</v-alert>
      </v-card-text>
      <v-card-actions>
        <v-btn color="primary" :loading="loading" @click="submit">Отправить на проверку</v-btn>
      </v-card-actions>
    </v-card>

    <v-card v-else class="mt-4">
      <v-card-title>Результат</v-card-title>
      <v-card-text>
        <div><b>Баллы:</b> {{ result.total }} (Q1={{ result.score1 }}, Q2={{ result.score2 }})</div>
        <div class="mt-2"><b>Резюме:</b> {{ result.summary }}</div>

        <div class="mt-2" v-if="result.recommendations?.length">
          <b>Рекомендации:</b>
          <ul>
            <li v-for="(r, idx) in result.recommendations" :key="idx">{{ r }}</li>
          </ul>
        </div>

        <v-alert type="success" class="mt-3">{{ completionMessage }}</v-alert>
      </v-card-text>
    </v-card>
  </v-container>
</template>

<script setup>
import { computed, ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import http from '../api/http'

const route = useRoute()
const id = computed(() => route.params.id)

const q1 = ref('')
const q2 = ref('')

const answer1 = ref('')
const answer2 = ref('')

const loading = ref(false)
const error = ref('')

const submitted = ref(false)
const result = ref({})
const completionMessage = ref('Проверка ИИ завершена. Попытка завершена.')

onMounted(() => {
  q1.value = localStorage.getItem(`attempt_${id.value}_q1`) || ''
  q2.value = localStorage.getItem(`attempt_${id.value}_q2`) || ''
})

async function submit() {
  error.value = ''
  loading.value = true
  try {
    const res = await http.post(`/api/attempts/${id.value}/submit/`, {
      answer1: answer1.value,
      answer2: answer2.value,
    })
    result.value = res.data.result
    completionMessage.value = res.data.message || 'Проверка ИИ завершена. Попытка завершена.'
    submitted.value = true
  } catch (e) {
    error.value = e?.response?.data?.detail || 'Не удалось отправить ответы'
  } finally {
    loading.value = false
  }
}
</script>
