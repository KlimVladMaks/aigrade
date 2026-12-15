import { createApp } from 'vue'
import './style.css'
import App from './App.vue'
import { router } from './router'
// Импортируйте Vuetify и основные стили
import { createVuetify } from 'vuetify'
import 'vuetify/styles' // Базовые стили Vuetify
import '@mdi/font/css/materialdesignicons.css' // Иконки

const vuetify = createVuetify({
  theme: {
    defaultTheme: 'dark', // Можно указать 'dark' для темной темы
    themes: {
      light: {
        colors: {
          primary: '#1976D2', // Основной цвет
          secondary: '#424242', // Дополнительный цвет
          accent: '#82B1FF',
        },
      },
      dark: {
        colors: {
          primary: '#2196F3',
          secondary: '#FF8A65',
          accent: '#FF4081',
        },
      },
    },
  },
})

createApp(App).use(vuetify).use(router).mount('#app')


