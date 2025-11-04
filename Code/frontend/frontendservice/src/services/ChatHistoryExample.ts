/**
 * ChatHistoryExample - Example usage of ChatHistoryService
 * This file demonstrates how to use the ChatHistoryService for managing chat sessions
 */

import { ChatHistoryService, type ChatSession } from './ChatHistoryService'
import { type Message } from './ChatService'

export class ChatHistoryExample {
  private historyService: ChatHistoryService

  constructor() {
    this.historyService = new ChatHistoryService()
  }

  /**
   * Example: Create a new chat session
   */
  createNewSession(title?: string): ChatSession | null {
    const response = this.historyService.createSession(title)
    if (response.success && response.session) {
      console.log('Created new session:', response.session.title)
      return response.session
    }
    console.error('Failed to create session:', response.error)
    return null
  }

  /**
   * Example: Get all chat sessions
   */
  getAllSessions(): ChatSession[] {
    const response = this.historyService.getAllSessions()
    if (response.success && response.sessions) {
      console.log(`Found ${response.sessions.length} sessions`)
      return response.sessions
    }
    console.error('Failed to get sessions:', response.error)
    return []
  }

  /**
   * Example: Switch to a different session
   */
  switchToSession(sessionId: string): boolean {
    const response = this.historyService.switchToSession(sessionId)
    if (response.success) {
      console.log('Switched to session:', response.session?.title)
      return true
    }
    console.error('Failed to switch session:', response.error)
    return false
  }

  /**
   * Example: Add a message to current session
   */
  addMessage(content: string, role: 'user' | 'assistant'): boolean {
    const message: Message = {
      id: `msg_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
      content,
      role,
      timestamp: new Date()
    }

    const response = this.historyService.addMessageToCurrentSession(message)
    if (response.success) {
      console.log('Added message to current session')
      return true
    }
    console.error('Failed to add message:', response.error)
    return false
  }

  /**
   * Example: Update session title
   */
  updateSessionTitle(sessionId: string, newTitle: string): boolean {
    const response = this.historyService.updateSessionTitle(sessionId, newTitle)
    if (response.success) {
      console.log('Updated session title to:', newTitle)
      return true
    }
    console.error('Failed to update title:', response.error)
    return false
  }

  /**
   * Example: Delete a session
   */
  deleteSession(sessionId: string): boolean {
    const response = this.historyService.deleteSession(sessionId)
    if (response.success) {
      console.log('Deleted session:', response.session?.title)
      return true
    }
    console.error('Failed to delete session:', response.error)
    return false
  }

  /**
   * Example: Search sessions
   */
  searchSessions(query: string): ChatSession[] {
    const response = this.historyService.searchSessions(query)
    if (response.success && response.sessions) {
      console.log(`Found ${response.sessions.length} sessions matching "${query}"`)
      return response.sessions
    }
    console.error('Failed to search sessions:', response.error)
    return []
  }

  /**
   * Example: Get session statistics
   */
  getStats(): { totalSessions: number; totalMessages: number; currentSessionMessages: number } {
    const stats = this.historyService.getSessionStats()
    console.log('Session statistics:', stats)
    return stats
  }

  /**
   * Example: Demonstrate full workflow
   */
  demonstrateWorkflow(): void {
    console.log('=== Chat History Service Demo ===')
    
    // Create a new session
    const session = this.createNewSession('Demo Chat Session')
    if (!session) return

    // Add some messages
    this.addMessage('Hello, how are you?', 'user')
    this.addMessage('I am doing well, thank you! How can I help you today?', 'assistant')
    this.addMessage('Can you help me with a coding problem?', 'user')
    this.addMessage('Of course! I\'d be happy to help you with your coding problem. What specific issue are you facing?', 'assistant')

    // Update session title
    this.updateSessionTitle(session.id, 'Coding Help Session')

    // Create another session
    const session2 = this.createNewSession('Another Chat')

    // Add message to new session
    this.addMessage('This is a different conversation', 'user')

    // Get all sessions
    const allSessions = this.getAllSessions()
    console.log('All sessions:', allSessions.map(s => ({ id: s.id, title: s.title, messageCount: s.messages.length })))

    // Search sessions
    const codingSessions = this.searchSessions('coding')
    console.log('Sessions about coding:', codingSessions.map(s => s.title))

    // Get statistics
    const stats = this.getStats()
    console.log('Final statistics:', stats)

    // Switch back to first session
    this.switchToSession(session.id)

    console.log('=== Demo Complete ===')
  }
}

// Example usage:
// const example = new ChatHistoryExample()
// example.demonstrateWorkflow()
