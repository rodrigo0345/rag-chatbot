/**
 * ChatService - Handles all chat-related operations following SOLID and DRY principles
 * 
 * Single Responsibility: Manages chat messages and AI responses
 * Open/Closed: Extensible for different AI providers
 * Liskov Substitution: Interface-based design
 * Interface Segregation: Separate concerns for different operations
 * Dependency Inversion: Depends on abstractions, not concretions
 */

export interface Message {
  id: string
  content: string
  role: 'user' | 'assistant'
  timestamp: Date
  isTyping?: boolean
}

export interface ChatResponse {
  message: Message
  success: boolean
  error?: string
}

export interface AIProvider {
  generateResponse(userInput: string): Promise<string>
  isAvailable(): boolean
}

/**
 * Mock AI Provider - Simulates ChatGPT-like responses
 */
export class MockAIProvider implements AIProvider {
  private readonly responses = [
    "I'd be happy to help you with that! Could you provide more details?",
    "That's an interesting question. Let me think about this...",
    "I understand what you're asking. Here's my perspective:",
    "Thanks for sharing that with me. Here's what I think:",
    "That's a great point! Have you considered the following:",
    "I'm here to assist you. Let me help you work through this:",
    "That's a thoughtful question. Here's my suggestion:",
    "I appreciate you bringing this up. Let's explore this together:",
  ]

  private readonly contextualResponses = {
    greeting: [
      "Hello! I'm your AI assistant. How can I help you today?",
      "Hi there! What can I assist you with?",
      "Hello! I'm ready to help. What would you like to know?"
    ],
    help: [
      "I'm here to help! What specific assistance do you need?",
      "I'd be happy to assist you. What can I help you with?",
      "Let me know what you need help with and I'll do my best to assist."
    ],
    thanks: [
      "You're very welcome! I'm always here to help.",
      "My pleasure! Feel free to ask if you need anything else.",
      "Happy to help! Let me know if you have other questions."
    ],
    time: [
      `The current time is ${new Date().toLocaleTimeString()}`,
      `It's currently ${new Date().toLocaleString()}`,
      `Right now it's ${new Date().toLocaleTimeString()}`
    ],
    weather: [
      "I don't have access to real-time weather data, but I can help you find weather services or discuss weather-related topics!",
      "I can't check current weather conditions, but I'm happy to help you with weather-related questions or find you a weather service.",
      "While I can't access live weather data, I can certainly help you with weather information or connect you with weather services."
    ]
  }

  async generateResponse(userInput: string): Promise<string> {
    // Simulate network delay
    await new Promise(resolve => setTimeout(resolve, 1000 + Math.random() * 2000))
    
    const input = userInput.toLowerCase().trim()
    
    // Contextual responses
    if (this.isGreeting(input)) {
      return this.getRandomResponse(this.contextualResponses.greeting)
    }
    
    if (this.isHelpRequest(input)) {
      return this.getRandomResponse(this.contextualResponses.help)
    }
    
    if (this.isThanks(input)) {
      return this.getRandomResponse(this.contextualResponses.thanks)
    }
    
    if (this.isTimeRequest(input)) {
      return this.getRandomResponse(this.contextualResponses.time)
    }
    
    if (this.isWeatherRequest(input)) {
      return this.getRandomResponse(this.contextualResponses.weather)
    }
    
    // Default contextual response
    return this.getRandomResponse(this.responses)
  }

  isAvailable(): boolean {
    return true // Mock is always available
  }

  private isGreeting(input: string): boolean {
    const greetings = ['hello', 'hi', 'hey', 'good morning', 'good afternoon', 'good evening']
    return greetings.some(greeting => input.includes(greeting))
  }

  private isHelpRequest(input: string): boolean {
    const helpKeywords = ['help', 'assist', 'support', 'how to', 'can you help']
    return helpKeywords.some(keyword => input.includes(keyword))
  }

  private isThanks(input: string): boolean {
    const thanksKeywords = ['thanks', 'thank you', 'appreciate', 'grateful']
    return thanksKeywords.some(keyword => input.includes(keyword))
  }

  private isTimeRequest(input: string): boolean {
    const timeKeywords = ['time', 'date', 'what time', 'current time']
    return timeKeywords.some(keyword => input.includes(keyword))
  }

  private isWeatherRequest(input: string): boolean {
    const weatherKeywords = ['weather', 'temperature', 'rain', 'sunny', 'cloudy']
    return weatherKeywords.some(keyword => input.includes(keyword))
  }

  private getRandomResponse(responses: string[]): string {
    return responses[Math.floor(Math.random() * responses.length)] || "I'm here to help!"
  }
}

/**
 * Chat Service - Main service for managing chat operations
 */
export class ChatService {
  private messages: Set<Message> = new Set()
  private aiProvider: AIProvider
  private isProcessing = false

  constructor(aiProvider: AIProvider = new MockAIProvider()) {
    this.aiProvider = aiProvider
  }

  /**
   * Get all messages
   */
  getMessages(): Set<Message> {
    return new Set([...this.messages])
  }

  /**
   * Add a user message
   */
  async addUserMessage(content: string): Promise<ChatResponse> {
    if (!content.trim()) {
      return {
        message: {} as Message,
        success: false,
        error: 'Message content cannot be empty'
      }
    }

    const userMessage: Message = {
      id: this.generateId(),
      content: content.trim(),
      role: 'user',
      timestamp: new Date()
    }

    this.messages.add(userMessage)

    // Generate AI response
    const aiResponse = await this.generateAIResponse(userMessage.content)
    
    return {
      message: userMessage,
      success: true
    }
  }

  /**
   * Generate AI response for the latest user message
   */
  async generateAIResponse(userInput: string): Promise<ChatResponse> {
    if (this.isProcessing) {
      return {
        message: {} as Message,
        success: false,
        error: 'Already processing a request'
      }
    }

    this.isProcessing = true

    try {
      if (!this.aiProvider.isAvailable()) {
        throw new Error('AI provider is not available')
      }

      const aiContent = await this.aiProvider.generateResponse(userInput)
      
      const aiMessage: Message = {
        id: this.generateId(),
        content: aiContent,
        role: 'assistant',
        timestamp: new Date()
      }

      this.messages.add(aiMessage)

      return {
        message: aiMessage,
        success: true
      }
    } catch (error) {
      const errorMessage: Message = {
        id: this.generateId(),
        content: 'Sorry, I encountered an error. Please try again.',
        role: 'assistant',
        timestamp: new Date()
      }

      this.messages.add(errorMessage)

      return {
        message: errorMessage,
        success: false,
        error: error instanceof Error ? error.message : 'Unknown error'
      }
    } finally {
      this.isProcessing = false
    }
  }

  /**
   * Clear all messages
   */
  clearMessages(): void {
    this.messages = new Set()
  }

  /**
   * Get message count
   */
  getMessageCount(): number {
    return this.messages.size
  }

  /**
   * Check if service is processing
   */
  isCurrentlyProcessing(): boolean {
    return this.isProcessing
  }

  /**
   * Initialize with welcome message
   */
  initialize(): void {
    if (this.messages.size === 0) {
      const welcomeMessage: Message = {
        id: this.generateId(),
        content: "Hello! I'm your AI assistant. How can I help you today?",
        role: 'assistant',
        timestamp: new Date()
      }
      this.messages.add(welcomeMessage)
    }
  }

  /**
   * Generate unique ID
   */
  private generateId(): string {
    return `msg_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
  }

  /**
   * Set AI provider (for dependency injection)
   */
  setAIProvider(provider: AIProvider): void {
    this.aiProvider = provider
  }
}
