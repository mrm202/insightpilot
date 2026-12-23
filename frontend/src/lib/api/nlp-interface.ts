// lib/api/nlp-interface.ts
import { apiClient, uploadClient } from './client'

export interface NLPQuery {
  query: string
  conversation_id?: string
}

export interface NLPQueryTaskResponse {
  task_id: string
  session_id: string
  status: string
  message: string
}

export interface NLPQueryStatusResponse {
  task_id: string
  session_id: string
  status: string
  progress: number
  current_step: string[] | null
  message: ChatHistoryMessage | null
  error_message: string | null
  created_at: string | null
  completed_at: string | null
}

export interface ChatSession {
  session_id: string
  session_title: string | null
  created_at: string | null
  updated_at: string | null
  turn_count: number
  is_active: boolean
  message_count: number
  last_message_at: string | null
}

export interface ChatSessionsResponse {
  user_id: string
  sessions: ChatSession[]
  pagination: { skip: number; limit: number; total: number; has_more: boolean }
}

export interface SuggestedAction {
  text: string
  type: 'query' | 'action'
}

export interface ChatHistoryMessage {
  id: number
  role: 'user' | 'assistant' | 'system'
  content: string
  timestamp: string | null
  suggested_actions?: SuggestedAction[] | null
  metadata: Record<string, any>
}

export interface ChatHistoryResponse {
  session_id: string
  user_id: string
  messages: ChatHistoryMessage[]
  pagination: { skip: number; limit: number; total: number; has_more: boolean }
  session_info: { turn_count: number; created_at: string | null; is_active: boolean; session_title: string | null }
}

export interface SessionTitleResponse {
  message: string
  session_id: string
  session_title: string
}

export interface SessionStatusResponse {
  message: string
  session_id: string
  is_active: boolean
}

export interface BulkSessionStatusResponse {
  message: string
  requested: number
  updated: number
  final_state: boolean
}

export interface PermanentDeleteResponse {
  message: string
  session_id: string
}

export interface BulkPermanentDeleteResponse {
  message: string
  requested: number
  deleted: number
}

export const nlpAPI = {
  async processQuery(query: NLPQuery): Promise<NLPQueryTaskResponse> {
    const response = await apiClient.post('/nlp/query', query)
    return response.data
  },

  async getQueryStatus(taskId: string): Promise<NLPQueryStatusResponse> {
    const response = await apiClient.get(`/nlp/query-status/${taskId}`)
    return response.data
  },

  // Get whole list of sessions for a user
  async getChatSessions(skip: number = 0, limit: number = 10, activeOnly: boolean = true): Promise<ChatSessionsResponse> {
    const params = new URLSearchParams({
      skip: skip.toString(),
      limit: limit.toString(),
      active_only: activeOnly.toString(),
    })
    const response = await apiClient.get(`/nlp/chat-sessions?${params}`)
    return response.data
  },

  // Get all messages in a session
  async getChatHistory(sessionId: string, skip: number = 0, limit: number = 20): Promise<ChatHistoryResponse> {
    const params = new URLSearchParams({
      skip: skip.toString(),
      limit: limit.toString(),
    })
    const response = await apiClient.get(`/nlp/chat-history/${sessionId}?${params}`)
    return response.data
  },

  async updateSessionTitle(sessionId: string, title: string): Promise<SessionTitleResponse> {
    const response = await apiClient.patch(`/nlp/chat-history/${sessionId}/title`, { session_title: title })
    return response.data
  },

  async updateSessionStatus(sessionId: string, isActive: boolean): Promise<SessionStatusResponse> {
    const response = await apiClient.patch(`/nlp/chat-history/${sessionId}`, { is_active: isActive })
    return response.data
  },

  async bulkUpdateSessionStatus(sessionIds: string[], isActive: boolean): Promise<BulkSessionStatusResponse> {
    const response = await apiClient.patch('/nlp/chat-history', { session_ids: sessionIds, is_active: isActive })
    return response.data
  },

  async permanentDeleteSession(sessionId: string): Promise<PermanentDeleteResponse> {
    const response = await apiClient.delete(`/nlp/chat-history/${sessionId}/permanent`)
    return response.data
  },

  async bulkPermanentDeleteSessions(sessionIds: string[]): Promise<BulkPermanentDeleteResponse> {
    const response = await apiClient.delete('/nlp/chat-history', { data: { session_ids: sessionIds } })
    return response.data
  },

  async getStreamToken(): Promise<{ stream_token: string }> {
    const response = await apiClient.post('/nlp/stream-token')
    return response.data
  },
}