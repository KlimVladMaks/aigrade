<template>
  <v-container>
    <v-card class="mb-4">
      <v-card-title>Лабораторные</v-card-title>
      <v-card-text>
        <v-alert v-if="error" type="error">{{ error }}</v-alert>
      </v-card-text>
    </v-card>

    <v-row>
      <v-col v-for="lab in labs" :key="lab.id" cols="12" md="6">
        <v-card>
          <v-card-title>{{ lab.title }}</v-card-title>
          <v-card-text>
            <div class="text-body-2">{{ lab.topic }}</div>
            <div class="text-caption mt-2">
              Осталось попыток: {{ lab.remaining_attempts == null ? 'Без лимита' : lab.remaining_attempts }}
            </div>
          </v-card-text>
          <v-card-actions>
            <v-btn color="primary" :loading="startingId === lab.id" @click="startLab(lab.id)">
              Начать
            </v-btn>
          </v-card-actions>
        </v-card>
      </v-col>
    </v-row>
  </v-container>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import http from '../api/http'

const router = useRouter()
const labs = ref([])
const error = ref('')
const startingId = ref(null)

async function loadLabs() {
  error.value = ''
  try {
    const res = await http.get('/api/labs/')
    labs.value = res.data
  } catch (e) {
    error.value = 'Не удалось загрузить лабы. Вы точно залогинены?'
  }
}

async function startLab(labId) {
  startingId.value = labId
  error.value = ''
  try {
    const res = await http.post(`/api/labs/${labId}/start/`)
    const attemptId = res.data.attempt.id
    // Сохраним вопросы в localStorage (можно и в state, но для MVP так проще)
    localStorage.setItem(`attempt_${attemptId}_q1`, res.data.questions.q1)
    localStorage.setItem(`attempt_${attemptId}_q2`, res.data.questions.q2)
    router.push(`/attempt/${attemptId}`)
  } catch (e) {
    error.value = e?.response?.data?.detail || 'Не удалось начать попытку'
  } finally {
    startingId.value = null
  }
}

onMounted(loadLabs)
</script>
