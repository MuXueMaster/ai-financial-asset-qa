import { useChatStore } from '../stores/chat'
import type { SSEEvent } from '../types/chat'

export function useChat() {
  const store = useChatStore()

  async function sendMessage(text: string) {
    if (!text.trim() || store.isLoading) return

    store.addUserMessage(text)
    const assistantMsg = store.addAssistantMessage()
    store.isLoading = true

    const history = store.currentMessages
      .filter(m => !m.isStreaming)
      .slice(-10, -1) // 最近 5 轮（不含刚加的 assistant 占位）
      .map(m => ({ role: m.role, content: m.content }))

    const controller = new AbortController()
    store.abortController = controller

    const resp = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: text, history }),
      signal: controller.signal,
    }).catch((err) => {
      if (err.name !== 'AbortError') {
        console.error('[SSE] fetch error', err)
        store.appendToken(assistantMsg.id, '\n\n> ⚠️ 请求失败，请检查后端服务是否启动。')
      }
      store.finalizeMessage(assistantMsg.id)
      return null
    })

    if (!resp || !resp.ok || !resp.body) {
      store.appendToken(assistantMsg.id, '\n\n> ⚠️ 服务响应异常，请稍后重试。')
      store.finalizeMessage(assistantMsg.id)
      return
    }

    const reader = resp.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read().catch(() => ({ done: true, value: undefined }))
      if (done) break
      if (!value) continue

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() ?? ''

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        const jsonStr = line.slice(6).trim()
        if (!jsonStr) continue

        let event: SSEEvent
        try {
          event = JSON.parse(jsonStr)
        } catch {
          continue
        }

        handleEvent(event, assistantMsg.id)
      }
    }

    store.finalizeMessage(assistantMsg.id)
  }

  function handleEvent(event: SSEEvent, msgId: string) {
    switch (event.type) {
      case 'token':
        store.appendToken(msgId, event.data as string)
        break
      case 'source_type':
        store.updateMessageMeta(msgId, { sourceType: event.data as any })
        break
      case 'sources':
        store.updateMessageMeta(msgId, { sources: event.data as any })
        break
      case 'step':
        store.updateMessageMeta(msgId, { step: event.data as string })
        break
      case 'tool_call':
        store.updateMessageMeta(msgId, { toolCall: event.data as any })
        break
      case 'route':
        store.updateMessageMeta(msgId, { routeInfo: event.data as any })
        break
      case 'error':
        store.appendToken(msgId, `\n\n> ⚠️ 错误：${event.data}`)
        store.finalizeMessage(msgId)
        break
      case 'done':
        store.finalizeMessage(msgId)
        break
    }
  }

  return {
    sendMessage,
    stopGeneration: store.stopGeneration,
  }
}
