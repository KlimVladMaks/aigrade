<template>
  <v-container>
    <v-card class="mb-4">
      <v-card-title class="d-flex align-center justify-space-between">
        <span>Мои лабораторные</span>
        <v-btn color="primary" @click="openCreateDialog">Создать лабу</v-btn>
      </v-card-title>
      <v-card-text>
        <v-alert v-if="error" type="error" class="mb-3">{{ error }}</v-alert>
        <v-alert v-if="successMessage" type="success" class="mb-3">{{ successMessage }}</v-alert>
      </v-card-text>
    </v-card>

    <v-row>
      <v-col v-for="lab in labs" :key="lab.id" cols="12" md="6">
        <v-card>
          <v-card-title>{{ lab.title }}</v-card-title>
          <v-card-text>
            <div class="text-body-2 mb-2">{{ lab.topic }}</div>
            <div class="text-caption">ID: {{ lab.id }}</div>
            <div class="text-caption">Лимит попыток: {{ formatAttemptLimit(lab.attempt_limit) }}</div>
            <div class="text-caption">Статус: {{ lab.is_active ? 'Активна' : 'Отключена' }}</div>
          </v-card-text>
          <v-card-actions>
            <v-btn color="primary" @click="goToAttempts(lab.id)">
              Посмотреть попытки студентов
            </v-btn>
            <v-btn variant="tonal" @click="openEditDialog(lab)">
              Редактировать
            </v-btn>
          </v-card-actions>
        </v-card>
      </v-col>
    </v-row>

    <v-alert
      v-if="!loading && !error && labs.length === 0"
      type="info"
      class="mt-4"
    >
      У вас пока нет лабораторных.
    </v-alert>

    <v-dialog v-model="createDialog" max-width="700">
      <v-card>
        <v-card-title>Создание лабораторной</v-card-title>
        <v-card-text>
          <v-text-field
            v-model="createForm.title"
            label="Название"
            :disabled="creating"
            required
          />
          <v-textarea
            v-model="createForm.topic"
            label="Тема"
            :disabled="creating"
            auto-grow
            required
          />
          <v-textarea
            v-model="createForm.system_instruction"
            label="Напиши тему лабы для ИИ"
            :disabled="creating"
            auto-grow
          />
          <v-text-field
            v-model="createForm.attempt_limit"
            type="number"
            label="Лимит попыток (пусто = без лимита)"
            :disabled="creating"
            min="1"
          />
          <v-switch
            v-model="createForm.is_active"
            label="Лаба активна"
            :disabled="creating"
            color="primary"
          />
          <v-alert v-if="createError" type="error" class="mt-2">{{ createError }}</v-alert>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" :disabled="creating" @click="createDialog = false">Отмена</v-btn>
          <v-btn color="primary" :loading="creating" @click="createLab">Создать</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-dialog v-model="editDialog" max-width="700">
      <v-card>
        <v-card-title>Редактирование лабораторной</v-card-title>
        <v-card-text>
          <v-text-field
            v-model="editForm.title"
            label="Название"
            :disabled="updating"
            required
          />
          <v-textarea
            v-model="editForm.topic"
            label="Тема"
            :disabled="updating"
            auto-grow
            required
          />
          <v-textarea
            v-model="editForm.system_instruction"
            label="Напиши тему лабы для ИИ"
            :disabled="updating"
            auto-grow
          />
          <v-text-field
            v-model="editForm.attempt_limit"
            type="number"
            label="Лимит попыток (пусто = без лимита)"
            :disabled="updating"
            min="1"
          />
          <v-switch
            v-model="editForm.is_active"
            label="Лаба активна"
            :disabled="updating"
            color="primary"
          />
          <v-alert v-if="editError" type="error" class="mt-2">{{ editError }}</v-alert>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" :disabled="updating" @click="editDialog = false">Отмена</v-btn>
          <v-btn color="primary" :loading="updating" @click="updateLab">Сохранить</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </v-container>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import http from '../api/http'

const router = useRouter()

const labs = ref([])
const loading = ref(false)
const creating = ref(false)
const updating = ref(false)
const createDialog = ref(false)
const editDialog = ref(false)
const error = ref('')
const createError = ref('')
const editError = ref('')
const successMessage = ref('')
const editingLabId = ref(null)

const createForm = reactive({
  title: '',
  topic: '',
  system_instruction: '',
  attempt_limit: '',
  is_active: true,
})

const editForm = reactive({
  title: '',
  topic: '',
  system_instruction: '',
  attempt_limit: '',
  is_active: true,
})

function normalizeListResponse(data) {
  return data?.results ?? data ?? []
}

function formatAttemptLimit(limit) {
  return limit == null ? 'Без лимита' : limit
}

function resetCreateForm() {
  createForm.title = ''
  createForm.topic = ''
  createForm.system_instruction = ''
  createForm.attempt_limit = ''
  createForm.is_active = true
}

function openCreateDialog() {
  createError.value = ''
  createDialog.value = true
}

function openEditDialog(lab) {
  editError.value = ''
  editingLabId.value = lab.id
  editForm.title = lab.title ?? ''
  editForm.topic = lab.topic ?? ''
  editForm.system_instruction = lab.system_instruction ?? ''
  editForm.attempt_limit = lab.attempt_limit ?? ''
  editForm.is_active = Boolean(lab.is_active)
  editDialog.value = true
}

function goToAttempts(labId) {
  router.push(`/teacher/labs/${labId}/attempts`)
}

function parseAttemptLimit(value) {
  const parsedLimit = value === '' || value == null ? null : Number(value)
  if (parsedLimit !== null && (!Number.isInteger(parsedLimit) || parsedLimit <= 0)) {
    return { value: null, error: 'Лимит попыток должен быть целым числом больше 0 или пустым' }
  }
  return { value: parsedLimit, error: '' }
}

async function loadLabs() {
  loading.value = true
  error.value = ''
  try {
    const res = await http.get('/api/teacher/labs/')
    labs.value = normalizeListResponse(res.data)
  } catch (e) {
    error.value = e?.response?.data?.detail || 'Не удалось загрузить лабораторные'
  } finally {
    loading.value = false
  }
}

async function createLab() {
  createError.value = ''
  successMessage.value = ''

  if (!createForm.title.trim() || !createForm.topic.trim() || !createForm.system_instruction.trim()) {
    createError.value = 'Заполните название, тему и system instruction лабораторной'
    return
  }

  const parsed = parseAttemptLimit(createForm.attempt_limit)
  if (parsed.error) {
    createError.value = parsed.error
    return
  }

  creating.value = true
  try {
    const payload = {
      title: createForm.title.trim(),
      topic: createForm.topic.trim(),
      system_instruction: createForm.system_instruction.trim(),
      attempt_limit: parsed.value,
      is_active: createForm.is_active,
    }
    const res = await http.post('/api/teacher/labs/', payload)
    labs.value = [res.data, ...labs.value]
    successMessage.value = 'Лабораторная создана'
    createDialog.value = false
    resetCreateForm()
  } catch (e) {
    if (e?.response?.data && typeof e.response.data === 'object') {
      createError.value = Object.entries(e.response.data)
        .map(([field, msgs]) => `${field}: ${Array.isArray(msgs) ? msgs.join(', ') : msgs}`)
        .join(' | ')
    } else {
      createError.value = e?.response?.data?.detail || 'Не удалось создать лабораторную'
    }
  } finally {
    creating.value = false
  }
}

async function updateLab() {
  editError.value = ''
  successMessage.value = ''

  if (!editForm.title.trim() || !editForm.topic.trim() || !editForm.system_instruction.trim()) {
    editError.value = 'Заполните название, тему и system instruction лабораторной'
    return
  }

  const parsed = parseAttemptLimit(editForm.attempt_limit)
  if (parsed.error) {
    editError.value = parsed.error
    return
  }

  updating.value = true
  try {
    const payload = {
      title: editForm.title.trim(),
      topic: editForm.topic.trim(),
      system_instruction: editForm.system_instruction.trim(),
      attempt_limit: parsed.value,
      is_active: editForm.is_active,
    }
    const res = await http.patch(`/api/teacher/labs/${editingLabId.value}/`, payload)
    labs.value = labs.value.map((lab) => (lab.id === editingLabId.value ? res.data : lab))
    successMessage.value = 'Лабораторная обновлена'
    editDialog.value = false
  } catch (e) {
    if (e?.response?.data && typeof e.response.data === 'object') {
      editError.value = Object.entries(e.response.data)
        .map(([field, msgs]) => `${field}: ${Array.isArray(msgs) ? msgs.join(', ') : msgs}`)
        .join(' | ')
    } else {
      editError.value = e?.response?.data?.detail || 'Не удалось обновить лабораторную'
    }
  } finally {
    updating.value = false
  }
}

onMounted(loadLabs)
</script>
