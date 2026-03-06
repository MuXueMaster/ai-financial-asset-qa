export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  sourceType?: 'market_api' | 'rag' | 'web_search' | 'hybrid'
  sources?: SourceItem[]
  toolCalls?: ToolCallItem[]
  isStreaming?: boolean
  steps?: string[]
  timestamp: Date
}

export interface SourceItem {
  type: 'knowledge' | 'web_search' | 'market_api'
  source: string
  section?: string
  snippet?: string
}

export interface ToolCallItem {
  tool: string
  input: string
  result?: string
}

export interface RouteInfo {
  question_type: 'market' | 'knowledge' | 'hybrid'
  ticker?: string
  company_name?: string
  time_range?: string
}

export interface ChatSession {
  id: string
  title: string
  messages: ChatMessage[]
  createdAt: Date
  updatedAt: Date
}

export interface SSEEvent {
  type: 'route' | 'step' | 'token' | 'source_type' | 'sources' | 'tool_call' | 'tool_result' | 'done' | 'error'
  data: unknown
}
