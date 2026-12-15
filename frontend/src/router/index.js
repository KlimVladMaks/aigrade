import { createRouter, createWebHistory } from 'vue-router'
import LoginView from '../views/LoginView.vue'
import LabsView from '../views/LabsView.vue'
import AttemptVue from '../views/AttemptView.vue'
import TeacherLabsView from '../views/TeacherLabsView.vue'
import TeacherAttemptsView from '../views/TeacherAttemptsView.vue'
import TeacherAttemptDetailView from '../views/TeacherAttemptDetailView.vue'
import http from '../api/http'


const routes = [
  {path : '/', redirect : '/labs'},
  {path : '/login', component : LoginView},
  {path : '/labs', component : LabsView},
  {path : '/attempt/:id', component : AttemptVue, props: true },
  {path : '/teacher/labs', component : TeacherLabsView},
  {path : '/teacher/labs/:id/attempts', component : TeacherAttemptsView, props: true},
  {path : '/teacher/attempt/:id', component : TeacherAttemptDetailView, props: true},

]

export const router = createRouter({
  history : createWebHistory(),
  routes,
})

router.beforeEach(async (to) => {
  const token = localStorage.getItem('access')
  if (to.path !== '/login' && !token) {
    return '/login'
  }

  let role = localStorage.getItem('role') || ''
  if (token && !role) {
    try {
      const meRes = await http.get('/api/auth/me/')
      role = meRes.data?.role || ''
      if (role) {
        localStorage.setItem('role', role)
      }
    } catch {
      localStorage.removeItem('access')
      localStorage.removeItem('refresh')
      localStorage.removeItem('role')
      return '/login'
    }
  }

  if (to.path === '/login' && token) {
    return role === 'teacher' ? '/teacher/labs' : '/labs'
  }

  if (to.path.startsWith('/teacher') && role !== 'teacher') {
    return '/labs'
  }

  if ((to.path === '/labs' || to.path.startsWith('/attempt/')) && role === 'teacher') {
    return '/teacher/labs'
  }

  return true
})
