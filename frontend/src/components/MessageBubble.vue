<template>
  <div
    :class="[
      'flex gap-3 animate-slide-up',
      message.role === 'user' ? 'flex-row-reverse' : 'flex-row',
    ]"
  >
    <!-- Avatar -->
    <div
      :class="[
        'flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold mt-1',
        message.role === 'user'
          ? 'bg-brand-600 text-white'
          : 'bg-gradient-to-br from-brand-500 to-purple-600 text-white',
      ]"
    >
      {{ message.role === 'user' ? 'U' : 'AI' }}
    </div>

    <!-- Bubble -->
    <div :class="['flex flex-col gap-1.5 max-w-[78%]', message.role === 'user' ? 'items-end' : 'items-start']">
      <!-- User message -->
      <div
        v-if="message.role === 'user'"
        class="bg-brand-600/80 backdrop-blur text-white px-4 py-3 rounded-2xl rounded-tr-sm text-sm leading-relaxed"
      >
        {{ message.content }}
      </div>

      <!-- Assistant message -->
      <div
        v-else
        class="w-full bg-surface-700 border border-surface-500 rounded-2xl rounded-tl-sm px-5 py-4"
      >
        <!-- Steps indicator -->
        <div v-if="message.steps && message.steps.length > 0 && message.isStreaming" class="mb-3">
          <div
            v-for="(step, i) in message.steps"
            :key="i"
            class="flex items-center gap-2 text-xs text-slate-400 mb-1"
          >
            <span class="w-1.5 h-1.5 rounded-full bg-brand-500 animate-pulse inline-block"></span>
            {{ step }}
          </div>
        </div>

        <!-- Loading dots -->
        <div v-if="message.isStreaming && !message.content" class="flex items-center gap-1 py-1">
          <span
            v-for="i in 3"
            :key="i"
            class="w-2 h-2 rounded-full bg-brand-500 animate-pulse-dot"
            :style="{ animationDelay: `${(i - 1) * 0.2}s` }"
          ></span>
        </div>

        <!-- Markdown content -->
        <div
          v-if="message.content"
          class="markdown-body"
          v-html="renderedContent"
        ></div>

        <!-- Streaming cursor -->
        <span
          v-if="message.isStreaming && message.content"
          class="inline-block w-0.5 h-4 bg-brand-400 ml-0.5 animate-cursor-blink align-middle"
        ></span>

        <!-- Footer: source badge + tool calls -->
        <div v-if="!message.isStreaming && message.content" class="mt-3 pt-3 border-t border-surface-500 flex flex-wrap items-center gap-2">
          <SourceBadge :source-type="message.sourceType" />

          <!-- Tool calls expand -->
          <button
            v-if="message.toolCalls && message.toolCalls.length > 0"
            class="text-xs text-slate-500 hover:text-slate-400 transition-colors flex items-center gap-1"
            @click="showTools = !showTools"
          >
            <ChevronDown :size="12" :class="showTools ? 'rotate-180' : ''" class="transition-transform" />
            {{ message.toolCalls.length }} 次工具调用
          </button>

          <span class="ml-auto text-xs text-slate-600">
            {{ formatTime(message.timestamp) }}
          </span>
        </div>

        <!-- Tool calls detail -->
        <div v-if="showTools && message.toolCalls?.length" class="mt-2 space-y-1.5">
          <div
            v-for="(tc, i) in message.toolCalls"
            :key="i"
            class="bg-surface-900 rounded-lg px-3 py-2 text-xs font-mono"
          >
            <span class="text-brand-400">{{ tc.tool }}</span>
            <span class="text-slate-500 mx-1">←</span>
            <span class="text-slate-400">{{ tc.input }}</span>
          </div>
        </div>

        <!-- Sources detail -->
        <div v-if="!message.isStreaming && message.sources?.length && showSources" class="mt-2 space-y-1">
          <div
            v-for="(src, i) in message.sources"
            :key="i"
            class="bg-surface-900 rounded px-3 py-2 text-xs text-slate-500"
          >
            <span class="text-slate-400 font-medium">{{ src.source }}</span>
            <span v-if="src.section" class="mx-1 text-slate-600">·</span>
            <span v-if="src.section" class="text-slate-500">{{ src.section }}</span>
            <p v-if="src.snippet" class="mt-1 text-slate-600 line-clamp-2">{{ src.snippet }}</p>
          </div>
        </div>

        <button
          v-if="!message.isStreaming && message.sources?.length"
          class="mt-1 text-xs text-slate-600 hover:text-slate-500 transition-colors"
          @click="showSources = !showSources"
        >
          {{ showSources ? '收起来源' : `查看 ${message.sources.length} 个来源` }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, nextTick } from 'vue'
import { ChevronDown } from 'lucide-vue-next'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import katex from 'katex'
import 'katex/dist/katex.min.css'
import SourceBadge from './SourceBadge.vue'
import type { ChatMessage } from '../types/chat'

const props = defineProps<{ message: ChatMessage }>()

const showTools = ref(false)
const showSources = ref(false)

// 数学公式渲染函数
const renderMathFormula = (text: string): string => {
  let processed = text
  
  console.log('开始处理数学公式，原始文本:', processed)
  
  // 最简单直接的方法：查找任何包含 LaTeX 命令的方括号内容
  processed = processed.replace(/\[([^\]]+)\]/g, (match, content) => {
    console.log('发现方括号内容:', match, '提取:', content)
    
    // 如果内容包含 LaTeX 特征命令
    if (content.includes('\\') && (content.includes('frac') || content.includes('text'))) {
      console.log('包含 LaTeX 命令，尝试渲染:', content)
      try {
        const result = katex.renderToString(content.trim(), {
          displayMode: true,
          throwOnError: false
        })
        console.log('KaTeX 渲染成功:', result)
        return result
      } catch (e) {
        console.error('KaTeX 渲染失败:', e, '原始内容:', content)
        return match
      }
    }
    
    // 检查是否是简单的等式格式（如：市盈率 = 股价 / 每股收益）
    if (content.includes('=') && content.includes('/')) {
      console.log('发现简单等式:', content)
      try {
        const parts = content.split(/\s*=\s*/)
        if (parts.length === 2) {
          const left = parts[0].trim()
          const rightParts = parts[1].split(/\s*\/\s*/)
          if (rightParts.length === 2) {
            const numerator = rightParts[0].trim()
            const denominator = rightParts[1].trim()
            const formula = `\\text{${left}} = \\frac{\\text{${numerator}}}{\\text{${denominator}}}`
            const result = katex.renderToString(formula, {
              displayMode: true,
              throwOnError: false
            })
            console.log('简单等式渲染成功:', result)
            return result
          }
        }
      } catch (e) {
        console.error('简单等式渲染失败:', e)
        return match
      }
    }
    
    return match
  })
  
  // 处理标准 LaTeX 格式 \( ... \) 和 \[ ... \]
  processed = processed.replace(/\\\(\s*(.+?)\s*\\\)/g, (match, formula) => {
    try {
      return katex.renderToString(formula.trim(), {
        displayMode: false,
        throwOnError: false
      })
    } catch (e) {
      return match
    }
  })
  
  processed = processed.replace(/\\\[\s*(.+?)\s*\\\]/g, (match, formula) => {
    try {
      return katex.renderToString(formula.trim(), {
        displayMode: true,
        throwOnError: false
      })
    } catch (e) {
      return match
    }
  })
  
  console.log('数学公式处理完成:', processed)
  return processed
}

const renderedContent = computed(() => {
  if (!props.message.content) return ''
  
  console.log('原始消息内容:', props.message.content)
  
  // 1. 先解析 Markdown
  const raw = marked.parse(props.message.content) as string
  console.log('Markdown 解析后:', raw)
  
  // 2. 处理数学公式
  const processed = renderMathFormula(raw)
  
  console.log('最终处理结果:', processed)
  return DOMPurify.sanitize(processed)
})

function formatTime(d: Date): string {
  return new Date(d).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}
</script>
