<template>
  <div class="h-screen w-screen bg-surface-900 flex flex-col overflow-hidden">

    <!-- Top Navbar -->
    <header class="flex-shrink-0 h-14 bg-surface-800 border-b border-surface-600 flex items-center px-4 gap-4 z-10">
      <button
        class="md:hidden p-2 text-slate-400 hover:text-slate-200 rounded-lg hover:bg-surface-600 transition-colors"
        @click="sidebarOpen = !sidebarOpen"
      >
        <Menu :size="18" />
      </button>

      <div class="flex items-center gap-2.5">
        <div class="w-7 h-7 rounded-lg bg-gradient-to-br from-brand-500 to-purple-600 flex items-center justify-center">
          <TrendingUp :size="15" class="text-white" />
        </div>
        <span class="font-semibold text-slate-50 text-base tracking-tight">FinAsset AI</span>
      </div>

      <div class="ml-auto flex items-center gap-3">
        <div class="hidden sm:flex items-center gap-1.5 bg-surface-700 border border-surface-500 rounded-lg px-3 py-1.5">
          <span class="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
          <span class="text-xs text-slate-400 font-mono">GPT-4o</span>
        </div>
      </div>
    </header>

    <!-- Body -->
    <div class="flex flex-1 overflow-hidden">

      <!-- Sidebar -->
      <aside
        :class="[
          'flex-shrink-0 w-64 bg-surface-800 border-r border-surface-600 flex flex-col transition-all duration-300 overflow-hidden',
          sidebarOpen ? 'flex' : 'hidden md:flex',
        ]"
      >
        <!-- New chat button -->
        <div class="p-3 border-b border-surface-600">
          <button
            class="w-full flex items-center justify-center gap-2 bg-brand-600/20 hover:bg-brand-600/30 border border-brand-500/40 text-brand-400 rounded-xl px-4 py-2.5 text-sm font-medium transition-all hover:border-brand-500/60"
            @click="newChat"
          >
            <Plus :size="16" />
            新建对话
          </button>
        </div>

        <!-- Session list -->
        <div class="flex-1 overflow-y-auto p-2">
          <div v-if="chatStore.sessions.length === 0" class="text-center py-8 text-slate-600 text-xs">
            暂无对话记录
          </div>
          <div
            v-for="session in chatStore.sessions"
            :key="session.id"
            :class="[
              'w-full flex items-center gap-2 px-3 py-2.5 rounded-xl text-left group transition-all duration-150 mb-1 cursor-pointer',
              session.id === chatStore.currentSessionId
                ? 'bg-brand-500/15 border border-brand-500/30 text-slate-100'
                : 'hover:bg-surface-700 border border-transparent text-slate-400 hover:text-slate-300',
            ]"
            @click="chatStore.switchSession(session.id)"
          >
            <MessageSquare :size="14" class="flex-shrink-0" />
            <span class="flex-1 text-sm truncate">{{ session.title }}</span>
            <button
              class="hidden group-hover:flex items-center text-slate-600 hover:text-red-400 transition-colors p-0.5 rounded"
              @click.stop="chatStore.deleteSession(session.id)"
            >
              <X :size="13" />
            </button>
          </div>
        </div>

        <!-- Footer -->
        <div class="p-3 border-t border-surface-600">
          <p class="text-xs text-slate-600 text-center">数据来源：Yahoo Finance · DuckDuckGo</p>
        </div>
      </aside>

      <!-- Main chat area -->
      <main class="flex flex-col flex-1 overflow-hidden">
        <ChatWindow
          ref="chatWindowRef"
          :messages="chatStore.currentMessages"
          @quick-send="handleQuickSend"
        />

        <InputBar
          ref="inputBarRef"
          :is-loading="chatStore.isLoading"
          @send="handleSend"
          @stop="chat.stopGeneration()"
        />
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, nextTick } from 'vue'
import { TrendingUp, Plus, MessageSquare, X, Menu } from 'lucide-vue-next'
import { useChatStore } from './stores/chat'
import { useChat } from './composables/useChat'
import ChatWindow from './components/ChatWindow.vue'
import InputBar from './components/InputBar.vue'

const chatStore = useChatStore()
const chat = useChat()

const sidebarOpen = ref(false)
const chatWindowRef = ref()
const inputBarRef = ref()

function newChat() {
  chatStore.createSession()
  sidebarOpen.value = false
  nextTick(() => inputBarRef.value?.focus())
}

async function handleSend(text: string) {
  await chat.sendMessage(text)
  nextTick(() => chatWindowRef.value?.scrollToBottom())
}

function handleQuickSend(text: string) {
  inputBarRef.value?.setValue(text)
  nextTick(() => handleSend(text))
}

// 自动创建初始会话
if (!chatStore.currentSessionId) {
  chatStore.createSession()
}

// 新消息时自动滚动
watch(
  () => chatStore.currentMessages.length,
  () => nextTick(() => chatWindowRef.value?.scrollToBottom())
)
</script>
