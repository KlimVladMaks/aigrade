<template>
  <v-app>
    <v-app-bar>
      <v-app-bar-title>Lab Checker</v-app-bar-title>
      <v-spacer />
      <v-btn v-if="role === 'student'" variant="text" to="/labs">Лабы</v-btn>
      <v-btn v-if="role === 'teacher'" variant="text" to="/teacher/labs">Преподаватель</v-btn>
      <v-btn v-if="!isAuthenticated" variant="text" to="/login">Вход</v-btn>
      <v-btn v-if="isAuthenticated" variant="text" @click="logout">Выход</v-btn>
    </v-app-bar>


    <v-main>
      <router-view />
    </v-main>
  </v-app>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http from './api/http'

const route = useRoute()
const router = useRouter()
const role = ref(localStorage.getItem('role') || '')
const isAuthenticated = ref(Boolean(localStorage.getItem('access')))

function syncAuthState() {
  role.value = localStorage.getItem('role') || ''
  isAuthenticated.value = Boolean(localStorage.getItem('access'))
}

async function loadRoleIfNeeded() {
  const token = localStorage.getItem('access')
  if (!token || role.value) {
    return
  }
  try {
    const res = await http.get('/api/auth/me/')
    role.value = res.data?.role || ''
    if (role.value) {
      localStorage.setItem('role', role.value)
    }
  } catch {
    role.value = ''
    localStorage.removeItem('role')
  }
}

function logout() {
  localStorage.removeItem('access')
  localStorage.removeItem('refresh')
  localStorage.removeItem('role')
  syncAuthState()
  router.push('/login')
}

watch(() => route.fullPath, syncAuthState)
onMounted(() => {
  syncAuthState()
  loadRoleIfNeeded()
})

</script>
