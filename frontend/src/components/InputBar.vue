<template>
  <div class="flex-shrink-0 px-4 pb-4 pt-2">
    <div class="max-w-3xl mx-auto">
      <div
        class="flex items-end gap-3 bg-surface-600 border border-surface-500 focus-within:border-brand-500/60 rounded-2xl px-4 py-3 transition-all duration-200 shadow-lg"
      >
        <textarea
          ref="inputRef"
          v-model="inputText"
          placeholder="输入问题，如：BABA 最近 7 天走势如何？"
          class="flex-1 bg-transparent text-slate-100 placeholder-slate-500 text-sm resize-none outline-none leading-relaxed max-h-36 min-h-[24px]"
          rows="1"
          @keydown.enter.exact.prevent="handleSend"
          @keydown.enter.shift.exact="addNewline"
          @input="autoResize"
        ></textarea>

        <!-- Stop button -->
        <button
          v-if="isLoading"
          class="flex-shrink-0 w-9 h-9 rounded-xl bg-red-500/20 hover:bg-red-500/30 border border-red-500/40 flex items-center justify-center text-red-400 transition-all hover:scale-105"
          @click="emit('stop')"
          title="停止生成"
        >
          <Square :size="14" />
        </button>

        <!-- Send button -->
        <button
          v-else
          :disabled="!inputText.trim()"
          class="flex-shrink-0 w-9 h-9 rounded-xl flex items-center justify-center transition-all duration-200 hover:scale-105 disabled:opacity-30 disabled:cursor-not-allowed"
          :class="inputText.trim()
            ? 'bg-gradient-to-br from-brand-500 to-brand-600 text-white shadow-lg shadow-brand-500/25 hover:from-brand-400 hover:to-brand-500'
            : 'bg-surface-500 text-slate-500'"
          @click="handleSend"
        >
          <SendHorizonal :size="16" />
        </button>
      </div>

      <p class="text-center text-xs text-slate-600 mt-2">
        Enter 发送 · Shift+Enter 换行 · 数据来源：Yahoo Finance & DuckDuckGo
      </p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, nextTick } from 'vue'
import { SendHorizonal, Square } from 'lucide-vue-next'

const props = defineProps<{ isLoading: boolean }>()
const emit = defineEmits<{
  send: [text: string]
  stop: []
}>()

const inputText = ref('')
const inputRef = ref<HTMLTextAreaElement>()

function handleSend() {
  const text = inputText.value.trim()
  if (!text || props.isLoading) return
  emit('send', text)
  inputText.value = ''
  nextTick(() => {
    if (inputRef.value) {
      inputRef.value.style.height = 'auto'
    }
  })
}

function addNewline() {
  inputText.value += '\n'
  nextTick(() => autoResize())
}

function autoResize() {
  const el = inputRef.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = Math.min(el.scrollHeight, 144) + 'px'
}

function focus() {
  inputRef.value?.focus()
}

defineExpose({ focus, setValue: (v: string) => { inputText.value = v } })
</script>
