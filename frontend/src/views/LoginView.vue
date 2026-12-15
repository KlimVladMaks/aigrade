<template>
  <v-container style="max-width: 560px; margin-top: 72px;">
    <v-card>
      <v-card-title>{{ isRegisterMode ? 'Регистрация студента' : 'Вход' }}</v-card-title>
      <v-card-text>
        <template v-if="isRegisterMode">
          <v-text-field v-model="lastName" label="Фамилия" />
          <v-text-field v-model="firstName" label="Имя" />
          <v-text-field v-model="middleName" label="Отчество" />
        </template>

        <v-text-field v-model="username" label="ИСУ" />
        <v-text-field v-model="password" label="Пароль" type="password" />

        <v-alert v-if="error" type="error" class="mt-2">{{ error }}</v-alert>
        <v-alert v-if="success" type="success" class="mt-2">{{ success }}</v-alert>
      </v-card-text>

      <v-card-actions class="d-flex justify-space-between">
        <v-btn variant="text" @click="toggleMode">
          {{ isRegisterMode ? 'Уже есть аккаунт? Войти' : 'Нет аккаунта? Зарегистрироваться' }}
        </v-btn>
        <v-btn
          :loading="loading"
          color="primary"
          @click="isRegisterMode ? registerStudent() : login()"
        >
          {{ isRegisterMode ? 'Зарегистрироваться' : 'Войти' }}
        </v-btn>
      </v-card-actions>
    </v-card>
  </v-container>
</template>



<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import http from '../api/http'

const router = useRouter()
const isRegisterMode = ref(false)

const firstName = ref('')
const lastName = ref('')
const middleName = ref('')
const username = ref('')
const password = ref('')

const loading = ref(false)
const error = ref('')
const success = ref('')

function toggleMode() {
  isRegisterMode.value = !isRegisterMode.value
  error.value = ''
  success.value = ''
}


async function login() {
  error.value = ''
  success.value = ''
  loading.value = true
  try {
    const tokenRes = await http.post('/api/auth/token/', {
      username: username.value,
      password: password.value,
    })
    localStorage.setItem('access', tokenRes.data.access)
    localStorage.setItem('refresh', tokenRes.data.refresh)

    const meRes = await http.get('/api/auth/me/')
    const role = meRes.data?.role || ''
    localStorage.setItem('role', role)

    router.push(role === 'teacher' ? '/teacher/labs' : '/labs')
  } catch (e) {
    localStorage.removeItem('access')
    localStorage.removeItem('refresh')
    localStorage.removeItem('role')
    error.value = e?.response?.data?.detail || 'Неверный ИСУ или пароль'
  } finally {
    loading.value = false
  }
}

async function registerStudent() {
  error.value = ''
  success.value = ''

  if (!lastName.value.trim() || !firstName.value.trim() || !middleName.value.trim() || !username.value.trim() || !password.value) {
    error.value = 'Заполните фамилию, имя, отчество, ИСУ и пароль'
    return
  }

  loading.value = true
  try {
    await http.post('/api/auth/register/', {
      last_name: lastName.value.trim(),
      first_name: firstName.value.trim(),
      middle_name: middleName.value.trim(),
      username: username.value.trim(),
      password: password.value,
    })

    success.value = 'Регистрация прошла успешно. Теперь войдите в систему.'
    isRegisterMode.value = false
    password.value = ''
  } catch (e) {
    if (e?.response?.data && typeof e.response.data === 'object') {
      error.value = e.response.data.detail || Object.values(e.response.data).join(' ')
    } else {
      error.value = 'Не удалось зарегистрироваться'
    }
  } finally {
    loading.value = false
  }
}


</script>
