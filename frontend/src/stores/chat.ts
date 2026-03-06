import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { ChatSession, ChatMessage, RouteInfo, SourceItem, ToolCallItem } from '../types/chat'

function genId(): string {
  return Date.now().toString(36) + Math.random().toString(36).slice(2, 7)
}

export const useChatStore = defineStore('chat', () => {
  const sessions = ref<ChatSession[]>([])
  const currentSessionId = ref<string | null>(null)
  const isLoading = ref(false)
  const abortController = ref<AbortController | null>(null)

  const currentSession = computed(() =>
    sessions.value.find(s => s.id === currentSessionId.value) ?? null
  )

  const currentMessages = computed(() =>
    currentSession.value?.messages ?? []
  )

  function createSession(): ChatSession {
    const session: ChatSession = {
      id: genId(),
      title: '新对话',
      messages: [],
      createdAt: new Date(),
      updatedAt: new Date(),
    }
    sessions.value.unshift(session)
    currentSessionId.value = session.id
    return session
  }

  function switchSession(id: string) {
    currentSessionId.value = id
  }

  function deleteSession(id: string) {
    const idx = sessions.value.findIndex(s => s.id === id)
    if (idx !== -1) sessions.value.splice(idx, 1)
    if (currentSessionId.value === id) {
      currentSessionId.value = sessions.value[0]?.id ?? null
    }
  }

  function ensureSession(): ChatSession {
    if (!currentSession.value) {
      return createSession()
    }
    return currentSession.value
  }

  function addUserMessage(content: string): ChatMessage {
    const session = ensureSession()
    const msg: ChatMessage = {
      id: genId(),
      role: 'user',
      content,
      timestamp: new Date(),
    }
    session.messages.push(msg)
    if (session.messages.length === 1) {
      session.title = content.slice(0, 30) + (content.length > 30 ? '...' : '')
    }
    session.updatedAt = new Date()
    return msg
  }

  function addAssistantMessage(): ChatMessage {
    const session = ensureSession()
    const msg: ChatMessage = {
      id: genId(),
      role: 'assistant',
      content: '',
      isStreaming: true,
      steps: [],
      toolCalls: [],
      timestamp: new Date(),
    }
    session.messages.push(msg)
    return msg
  }

  function appendToken(msgId: string, token: string) {
    const session = currentSession.value
    if (!session) return
    const msg = session.messages.find(m => m.id === msgId)
    if (msg) {
      msg.content += token
      session.updatedAt = new Date()
    }
  }

  function updateMessageMeta(
    msgId: string,
    meta: {
      sourceType?: ChatMessage['sourceType']
      sources?: SourceItem[]
      routeInfo?: RouteInfo
      step?: string
      toolCall?: ToolCallItem
    }
  ) {
    const session = currentSession.value
    if (!session) return
    const msg = session.messages.find(m => m.id === msgId)
    if (!msg) return
    if (meta.sourceType !== undefined) msg.sourceType = meta.sourceType
    if (meta.sources !== undefined) msg.sources = meta.sources
    if (meta.step !== undefined) msg.steps = [...(msg.steps ?? []), meta.step]
    if (meta.toolCall !== undefined) msg.toolCalls = [...(msg.toolCalls ?? []), meta.toolCall]
  }

  function finalizeMessage(msgId: string) {
    const session = currentSession.value
    if (!session) return
    const msg = session.messages.find(m => m.id === msgId)
    if (msg) {
      msg.isStreaming = false
    }
    isLoading.value = false
  }

  function stopGeneration() {
    abortController.value?.abort()
    abortController.value = null
    isLoading.value = false
    // 标记当前流式消息为完成
    const session = currentSession.value
    if (session) {
      const streamingMsg = session.messages.find(m => m.isStreaming)
      if (streamingMsg) streamingMsg.isStreaming = false
    }
  }

  return {
    sessions,
    currentSessionId,
    currentSession,
    currentMessages,
    isLoading,
    abortController,
    createSession,
    switchSession,
    deleteSession,
    ensureSession,
    addUserMessage,
    addAssistantMessage,
    appendToken,
    updateMessageMeta,
    finalizeMessage,
    stopGeneration,
  }
})
