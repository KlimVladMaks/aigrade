<template>
  <v-container>
    <v-card class="mb-4">
      <v-card-title class="d-flex align-center justify-space-between">
        <span>Попытки по лабораторной #{{ id }}</span>
        <v-btn variant="text" @click="goBackToLabs">Назад к лабам</v-btn>
      </v-card-title>
      <v-card-text>
        <v-alert v-if="error" type="error">{{ error }}</v-alert>
        <v-alert v-else-if="grantSuccess" type="success">{{ grantSuccess }}</v-alert>
      </v-card-text>
    </v-card>

    <v-card>
      <v-card-text>
        <v-expansion-panels v-if="studentGroups.length" multiple>
          <v-expansion-panel
            v-for="group in studentGroups"
            :key="group.student_isu"
          >
            <v-expansion-panel-title>
              <div class="d-flex align-center justify-space-between w-100 pr-4">
                <span>Студент: {{ group.student_fio }} (ИСУ: {{ group.student_isu }})</span>
                <div class="d-flex align-center ga-2">
                  <span class="text-caption">Попыток: {{ group.count }}</span>
                  <v-btn
                    size="small"
                    color="primary"
                    variant="tonal"
                    @click.stop="openGrantDialog(group.student_isu)"
                  >
                    Выдать попытку
                  </v-btn>
                </div>
              </div>
            </v-expansion-panel-title>

            <v-expansion-panel-text>
              <v-data-table
                :items="group.attempts"
                :headers="headers"
                :loading="loading"
                :items-per-page="-1"
                hide-default-footer
                item-key="id"
                density="comfortable"
                @click:row="rowClick"
              />
            </v-expansion-panel-text>
          </v-expansion-panel>
        </v-expansion-panels>

        <v-alert v-else-if="!loading" type="info">
          Попыток пока нет
        </v-alert>
      </v-card-text>
    </v-card>

    <TeacherGrantAllowanceDialog
      v-model="grantDialog"
      :lab-id="id"
      :student-isu="selectedStudentIsu"
      @granted="onGranted"
    />
  </v-container>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http from '../api/http'
import TeacherGrantAllowanceDialog from '../components/TeacherGrantAllowanceDialog.vue'

const route = useRoute()
const router = useRouter()
const id = computed(() => route.params.id)

const attempts = ref([])
const loading = ref(false)
const error = ref('')

const grantDialog = ref(false)
const selectedStudentIsu = ref(null)
const grantSuccess = ref('')

const headers = [
  { title: 'Статус', key: 'status' },
  { title: 'Stage', key: 'stage' },
  { title: 'Auto', key: 'total_score_auto' },
  { title: 'Final', key: 'total_score_final' },
  { title: 'Создано', key: 'created_at' },
]

const studentGroups = computed(() => {
  const groups = new Map()

  for (const attempt of attempts.value) {
    const studentIsu = attempt.student_isu ?? 'Не указан'
    if (!groups.has(studentIsu)) {
      groups.set(studentIsu, {
        student_fio: attempt.student_fio ?? 'Не указано',
        attempts: [],
      })
    }
    groups.get(studentIsu).attempts.push(attempt)
  }

  return [...groups.entries()]
    .map(([student_isu, groupData]) => {
      const sorted = [...groupData.attempts].sort(
        (a, b) => new Date(b.created_at) - new Date(a.created_at)
      )
      return {
        student_isu,
        student_fio: groupData.student_fio,
        attempts: sorted,
        count: sorted.length,
      }
    })
    .sort((a, b) => String(a.student_isu).localeCompare(String(b.student_isu), 'ru'))
})

async function loadAttempts() {
  loading.value = true
  error.value = ''
  try {
    const res = await http.get(`/api/teacher/labs/${id.value}/attempts/`)
    attempts.value = res.data.results ?? res.data
  } catch (e) {
    error.value = e?.response?.data?.detail || 'Не удалось загрузить попытки'
  } finally {
    loading.value = false
  }
}

function rowClick(_, row) {
  router.push({
    path: `/teacher/attempt/${row.item.id}/`,
    query: { lab: String(id.value) },
  })
}

function openGrantDialog(studentIsu) {
  selectedStudentIsu.value = studentIsu
  grantDialog.value = true
}

function onGranted() {
  grantSuccess.value = 'Доп. попытка выдана'
}

function goBackToLabs() {
  router.push('/teacher/labs')
}

onMounted(loadAttempts)
</script>
