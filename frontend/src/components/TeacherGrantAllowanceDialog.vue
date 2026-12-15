<template>
  <v-dialog v-model="open" max-width="420">
    <v-card>
      <v-card-title>Выдать доп. попытку</v-card-title>

      <v-card-text>
        <v-text-field
          v-model.number="extraAttempts"
          type="number"
          min="1"
          step="1"
          label="Количество попыток"
          :disabled="loading"
        />
        <v-alert v-if="error" type="error" class="mt-2">{{ error }}</v-alert>
      </v-card-text>

      <v-card-actions>
        <v-spacer />
        <v-btn variant="text" :disabled="loading" @click="open = false">Отмена</v-btn>
        <v-btn color="primary" :loading="loading" @click="submit">Выдать</v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import http from '../api/http'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  labId: { type: [String, Number], required: true },
  studentIsu: { type: [String, Number, null], default: null },
})

const emit = defineEmits(['update:modelValue', 'granted'])

const loading = ref(false)
const error = ref('')
const extraAttempts = ref(1)

const open = computed({
  get: () => props.modelValue,
  set: (v) => emit('update:modelValue', v),
})

watch(
  () => props.modelValue,
  (isOpen) => {
    if (isOpen) {
      error.value = ''
      extraAttempts.value = 1
    }
  }
)

async function submit() {
  error.value = ''

  const amount = Number(extraAttempts.value)
  if (!Number.isInteger(amount) || amount < 1) {
    error.value = 'Введите целое число от 1'
    return
  }

  loading.value = true
  try {
    await http.post(`/api/teacher/labs/${props.labId}/allowances/`, {
      student_isu: props.studentIsu,
      extra_attempts: amount,
    })
    emit('granted')
    open.value = false
    } catch (e) {
    error.value = e?.response?.data?.detail || 'Не удалось выдать попытку'
    } finally {
        loading.value = false
    }
}
</script>
