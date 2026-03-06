<template>
  <div ref="containerRef" class="flex-1 overflow-y-auto px-4 py-6 space-y-6 scroll-smooth">
    <!-- Empty state -->
    <div v-if="messages.length === 0" class="flex flex-col items-center justify-center h-full gap-8 pt-16">
      <div class="text-center">
        <div class="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-gradient-to-br from-brand-500 to-purple-600 mb-4 shadow-lg shadow-brand-500/20">
          <TrendingUp :size="28" class="text-white" />
        </div>
        <h2 class="text-xl font-semibold text-slate-50 mb-2">FinAsset AI</h2>
        <p class="text-slate-400 text-sm max-w-xs leading-relaxed">
          专业金融资产问答助手，支持实时行情查询与金融知识解答
        </p>
      </div>

      <!-- Quick questions -->
      <div class="grid grid-cols-2 gap-3 w-full max-w-xl">
        <button
          v-for="q in QUICK_QUESTIONS"
          :key="q.text"
          class="group text-left bg-surface-700 hover:bg-surface-600 border border-surface-500 hover:border-brand-500/50 rounded-xl px-4 py-3 transition-all duration-200"
          @click="emit('quick-send', q.text)"
        >
          <div class="flex items-start gap-2.5">
            <span class="text-lg mt-0.5">{{ q.icon }}</span>
            <div>
              <p class="text-slate-200 text-sm font-medium group-hover:text-brand-300 transition-colors">{{ q.text }}</p>
              <p class="text-slate-500 text-xs mt-0.5">{{ q.desc }}</p>
            </div>
          </div>
        </button>
      </div>
    </div>

    <!-- Messages -->
    <div v-else class="max-w-3xl mx-auto space-y-6 pb-4">
      <MessageBubble
        v-for="msg in messages"
        :key="msg.id"
        :message="msg"
      />
    </div>

    <!-- Scroll anchor -->
    <div ref="bottomRef"></div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, nextTick } from 'vue'
import { TrendingUp } from 'lucide-vue-next'
import MessageBubble from './MessageBubble.vue'
import type { ChatMessage } from '../types/chat'

defineProps<{ messages: ChatMessage[] }>()
const emit = defineEmits<{ 'quick-send': [text: string] }>()

const containerRef = ref<HTMLDivElement>()
const bottomRef = ref<HTMLDivElement>()

const QUICK_QUESTIONS = [
  { icon: '📈', text: 'BABA 最近 7 天涨跌如何？', desc: '阿里巴巴近期走势分析' },
  { icon: '🔍', text: '什么是市盈率？', desc: '金融概念解释' },
  { icon: '💹', text: 'TSLA 当前股价是多少？', desc: '特斯拉实时行情' },
  { icon: '📊', text: '收入和净利润的区别是什么？', desc: '财务指标对比' },
]

watch(
  () => [bottomRef.value],
  () => {
    nextTick(() => {
      bottomRef.value?.scrollIntoView({ behavior: 'smooth' })
    })
  }
)

// 新消息自动滚动
function scrollToBottom() {
  nextTick(() => {
    bottomRef.value?.scrollIntoView({ behavior: 'smooth' })
  })
}

defineExpose({ scrollToBottom })
</script>
