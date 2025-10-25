/**
 * ChatHistoryService - Manages multiple chat sessions and histories
 * Following SOLID and DRY principles for chat session management
 */

import { type Message } from './ChatService'

export interface ChatSession {
  id: string
  title: string
  messages: Set<Message>           // Keep as Set in memory
  createdAt: Date
  updatedAt: Date
  isActive: boolean
}

// Serializable version for storage
interface SerializableChatSession {
  id: string
  title: string
  messages: Message[]              // Array for JSON serialization
  createdAt: string                // ISO string
  updatedAt: string                // ISO string
  isActive: boolean
}

export interface ChatHistoryResponse {
  session?: ChatSession
  sessions?: ChatSession[]
  success: boolean
  error?: string
}

/**
 * Chat History Service - Manages multiple chat sessions
 */
export class ChatHistoryService {
  private sessions: ChatSession[] = []
  private currentSessionId: string | null = null
  private readonly STORAGE_KEY = 'chat_history_sessions'

  constructor() {
    this.loadSessionsFromStorage()
  }

  /**
   * Create a new chat session
   */
  createSession(title?: string): ChatHistoryResponse {
    try {
      const sessionId = this.generateSessionId()
      const now = new Date()
      
      const newSession: ChatSession = {
        id: sessionId,
        title: title || this.generateSessionTitle(),
        messages: new Set(),
        createdAt: now,
        updatedAt: now,
        isActive: true
      }

      if (this.currentSessionId) {
        this.deactivateCurrentSession()
      }

      this.sessions.push(newSession)
      this.currentSessionId = sessionId
      this.saveSessionsToStorage()

      return { session: newSession, success: true }
    } catch (error) {
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Failed to create session'
      }
    }
  }

  getAllSessions(): ChatHistoryResponse {
    try {
      const sortedSessions = [...this.sessions].sort(
        (a, b) => b.updatedAt.getTime() - a.updatedAt.getTime()
      )
      return { sessions: sortedSessions, success: true }
    } catch (error) {
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Failed to get sessions'
      }
    }
  }

  getCurrentSession(): ChatHistoryResponse {
    if (!this.currentSessionId) {
      return { success: false, error: 'No active session' }
    }

    const session = this.sessions.find(s => s.id === this.currentSessionId)
    if (!session) {
      return { success: false, error: 'Active session not found' }
    }

    return { session, success: true }
  }

  switchToSession(sessionId: string): ChatHistoryResponse {
    try {
      const session = this.sessions.find(s => s.id === sessionId)
      if (!session) {
        return { success: false, error: 'Session not found' }
      }

      if (this.currentSessionId) {
        this.deactivateCurrentSession()
      }

      session.isActive = true
      this.currentSessionId = sessionId
      this.saveSessionsToStorage()

      return { session, success: true }
    } catch (error) {
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Failed to switch session'
      }
    }
  }

  addMessageToCurrentSession(message: Message): ChatHistoryResponse {
    try {
      if (!this.currentSessionId) {
        return { success: false, error: 'No active session' }
      }

      const session = this.sessions.find(s => s.id === this.currentSessionId)
      if (!session) {
        return { success: false, error: 'Active session not found' }
      }

      session.messages.add(message)
      session.updatedAt = new Date()

      // Update title on first user message
      const userMessages = Array.from(session.messages).filter(m => m.role === 'user')
      if (message.role === 'user' && userMessages.length === 1) {
        session.title = this.truncateText(message.content, 50)
      }

      this.saveSessionsToStorage()
      return { session, success: true }
    } catch (error) {
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Failed to add message'
      }
    }
  }

  updateSessionTitle(sessionId: string, newTitle: string): ChatHistoryResponse {
    try {
      const session = this.sessions.find(s => s.id === sessionId)
      if (!session) {
        return { success: false, error: 'Session not found' }
      }

      session.title = newTitle.trim() || this.generateSessionTitle()
      session.updatedAt = new Date()
      this.saveSessionsToStorage()

      return { session, success: true }
    } catch (error) {
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Failed to update title'
      }
    }
  }

  deleteSession(sessionId: string): ChatHistoryResponse {
    try {
      const sessionIndex = this.sessions.findIndex(s => s.id === sessionId)
      if (sessionIndex === -1) {
        return { success: false, error: 'Session not found' }
      }

      const session = this.sessions[sessionIndex]
      this.sessions.splice(sessionIndex, 1)

      if (this.currentSessionId === sessionId) {
        this.currentSessionId = null
      }

      this.saveSessionsToStorage()
      return { session, success: true }
    } catch (error) {
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Failed to delete session'
      }
    }
  }

  clearAllSessions(): ChatHistoryResponse {
    try {
      this.sessions = []
      this.currentSessionId = null
      this.saveSessionsToStorage()
      return { success: true }
    } catch (error) {
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Failed to clear sessions'
      }
    }
  }

  getSessionStats() {
    const totalMessages = this.sessions.reduce((sum, session) => sum + session.messages.size, 0)
    const currentSession = this.sessions.find(s => s.id === this.currentSessionId)
    return {
      totalSessions: this.sessions.length,
      totalMessages,
      currentSessionMessages: currentSession?.messages.size || 0
    }
  }

  searchSessions(query: string): ChatHistoryResponse {
    try {
      const searchTerm = query.toLowerCase().trim()
      if (!searchTerm) {
        return this.getAllSessions()
      }

      const filteredSessions = this.sessions.filter(session => {
        if (session.title.toLowerCase().includes(searchTerm)) return true
        return Array.from(session.messages).some(msg =>
          msg.content.toLowerCase().includes(searchTerm)
        )
      })

      const sortedSessions = filteredSessions.sort((a, b) => {
        const aTitleMatch = a.title.toLowerCase().includes(searchTerm)
        const bTitleMatch = b.title.toLowerCase().includes(searchTerm)
        if (aTitleMatch && !bTitleMatch) return -1
        if (!aTitleMatch && bTitleMatch) return 1
        return b.updatedAt.getTime() - a.updatedAt.getTime()
      })

      return { sessions: sortedSessions, success: true }
    } catch (error) {
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Failed to search sessions'
      }
    }
  }

  // --- Private helpers ---

  private generateSessionId(): string {
    return `session_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
  }

  private generateSessionTitle(): string {
    const now = new Date()
    return `Chat ${now.toLocaleDateString()} ${now.toLocaleTimeString()}`
  }

  private truncateText(text: string, maxLength: number): string {
    return text.length <= maxLength ? text : text.substring(0, maxLength).trim() + '...'
  }

  private deactivateCurrentSession(): void {
    if (this.currentSessionId) {
      const session = this.sessions.find(s => s.id === this.currentSessionId)
      if (session) session.isActive = false
    }
  }

  private saveSessionsToStorage(): void {
    try {
      const serializableSessions: SerializableChatSession[] = this.sessions.map(s => ({
        id: s.id,
        title: s.title,
        messages: Array.from(s.messages), // Convert Set → Array
        createdAt: s.createdAt.toISOString(),
        updatedAt: s.updatedAt.toISOString(),
        isActive: s.isActive
      }))

      const data = {
        sessions: serializableSessions,
        currentSessionId: this.currentSessionId
      }

      localStorage.setItem(this.STORAGE_KEY, JSON.stringify(data))
    } catch (error) {
      console.warn('Failed to save sessions to localStorage:', error)
    }
  }

  private loadSessionsFromStorage(): void {
    try {
      const saved = localStorage.getItem(this.STORAGE_KEY)
      if (!saved) return

      const data = JSON.parse(saved)

      this.sessions = (data.sessions || []).map((s: SerializableChatSession) => ({
        ...s,
        messages: new Set(s.messages), // Convert Array → Set
        createdAt: new Date(s.createdAt),
        updatedAt: new Date(s.updatedAt)
      }))

      this.currentSessionId = data.currentSessionId || null
    } catch (error) {
      console.warn('Failed to load sessions from localStorage:', error)
      this.sessions = []
      this.currentSessionId = null
    }
  }
}