<template>
  <span
    :class="[
      'inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium border',
      config.bg, config.text, config.border
    ]"
  >
    <component :is="config.icon" :size="11" />
    {{ config.label }}
  </span>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { TrendingUp, BookOpen, Globe, Layers } from 'lucide-vue-next'
import type { ChatMessage } from '../types/chat'

const props = defineProps<{
  sourceType?: ChatMessage['sourceType']
}>()

const config = computed(() => {
  switch (props.sourceType) {
    case 'market_api':
      return {
        label: 'Market API',
        bg: 'bg-brand-500/10',
        text: 'text-brand-400',
        border: 'border-brand-500/30',
        icon: TrendingUp,
      }
    case 'rag':
      return {
        label: 'RAG 知识库',
        bg: 'bg-emerald-500/10',
        text: 'text-emerald-400',
        border: 'border-emerald-500/30',
        icon: BookOpen,
      }
    case 'web_search':
      return {
        label: 'Web Search',
        bg: 'bg-purple-500/10',
        text: 'text-purple-400',
        border: 'border-purple-500/30',
        icon: Globe,
      }
    case 'hybrid':
      return {
        label: 'Market + Web',
        bg: 'bg-amber-500/10',
        text: 'text-amber-400',
        border: 'border-amber-500/30',
        icon: Layers,
      }
    default:
      return {
        label: 'AI',
        bg: 'bg-slate-500/10',
        text: 'text-slate-400',
        border: 'border-slate-500/30',
        icon: Layers,
      }
  }
})
</script>
