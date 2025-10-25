<script setup lang="ts">
import { ref, onMounted, nextTick, watch } from 'vue'
import { ChatService, type Message } from '@/services/ChatService'
import { ChatHistoryService } from '@/services/ChatHistoryService'

// Initialize services
const chatService = new ChatService()
const historyService = new ChatHistoryService()
const messages = ref<Set<Message>>(new Set())
const newMessage = ref('')
const isProcessing = ref(false)
const messagesContainer = ref<HTMLElement>()
const textareaRef = ref<HTMLTextAreaElement>()

// Initialize chat
onMounted(() => {
  // Create or get current session
  const currentSessionResponse = historyService.getCurrentSession()
  if (!currentSessionResponse.success) {
    // Create new session if none exists
    const newSessionResponse = historyService.createSession()
    if (newSessionResponse.success) {
      chatService.initialize()
      messages.value = chatService.getMessages()
    }
  } else {
    // Load existing session messages
    messages.value = currentSessionResponse.session?.messages || new Set()
  }
})

// Send message function
const sendMessage = async () => {
  const content = newMessage.value.trim()
  if (!content || isProcessing.value) return

  newMessage.value = ''
  isProcessing.value = true
  adjustTextareaHeight()

  try {
    // Add user message
    const userResponse = await chatService.addUserMessage(content)
    if (userResponse.success && userResponse.message) {
      // Add to history service
      historyService.addMessageToCurrentSession(userResponse.message)
      messages.value = messages.value.add(userResponse.message)
      await scrollToBottom()
    }

    // Generate AI response
    const aiResponse = await chatService.generateAIResponse(content)
    if (aiResponse.success && aiResponse.message) {
      // Add to history service
      historyService.addMessageToCurrentSession(aiResponse.message)
      messages.value = messages.value.add(aiResponse.message)
      await scrollToBottom()
    }
  } catch (error) {
    console.error('Error sending message:', error)
  } finally {
    isProcessing.value = false
  }
}

// Handle enter key press
const handleKeyPress = (event: KeyboardEvent) => {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    sendMessage()
  }
}

// Auto-resize textarea
const adjustTextareaHeight = () => {
  if (textareaRef.value?.textContent.trim() != "")
    isProcessing.value = true

  if (textareaRef.value) {
    textareaRef.value.style.height = 'auto'
    textareaRef.value.style.height = `${Math.min(textareaRef.value.scrollHeight, 128)}px`
  }
}

// Watch for changes in newMessage to adjust textarea height
watch(newMessage, () => {
  nextTick(() => {
    adjustTextareaHeight()
  })
})

// Scroll to bottom of messages
const scrollToBottom = async () => {
  await nextTick()
  if (messagesContainer.value) {
    messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
  }
}

// Format timestamp
const formatTime = (date: Date): string => {
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

// Clear chat and create new session
const clearChat = () => {
  // Create new session
  const newSessionResponse = historyService.createSession()
  if (newSessionResponse.success) {
    chatService.clearMessages()
    chatService.initialize()
    messages.value = chatService.getMessages()
  }
}

// Handle image error
const handleImageError = (event: Event) => {
  const target = event.target as HTMLImageElement
  const fallback = target.nextElementSibling as HTMLElement
  if (target) target.style.display = 'none'
  if (fallback) fallback.style.display = 'flex'
}
</script>

<template>
  <div class="flex flex-col h-screen bg-chatgpt-bg">
    <!-- Header -->
    <div class="flex items-center justify-between px-4 py-3 bg-chatgpt-surface border-b border-chatgpt-border">
      <div class="flex items-center space-x-3">
        <div class="rounded-md flex items-center justify-center overflow-hidden">
          <img 
            src="/src/assets/logo.png" 
            alt="Keep Solution Chatbot" 
            class="w-full h-full object-cover"
            @error="handleImageError"
          />
          <div class="w-full h-full bg-chatgpt-accent rounded-full flex items-center justify-center" style="display: none;">
            <span class="text-sm font-semibold text-white">AI</span>
          </div>
        </div>
        <div>
          <h1 class="text-lg font-semibold text-chatgpt-text">Keep Solution Chatbot</h1>
          <p class="text-sm text-chatgpt-text-secondary">AI Assistant</p>
        </div>
      </div>
      <div class="flex items-center space-x-2">
        <button
          @click="clearChat"
          class="p-2 hover:bg-chatgpt-border rounded-lg transition-colors"
          title="New chat"
        >
          <svg class="w-5 h-5 text-chatgpt-text-secondary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" />
          </svg>
        </button>
      </div>
    </div>

    <!-- Messages Container -->
    <div 
      ref="messagesContainer"
      class="flex-1 overflow-y-auto chatgpt-scrollbar px-4 py-6 space-y-6"
    >
      <div v-if="messages.size === 0" class="flex flex-col items-center justify-center h-full text-center">
        <div class="w-16 h-16 bg-chatgpt-surface rounded-full flex items-center justify-center mb-4">
          <svg class="w-8 h-8 text-chatgpt-accent" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
          </svg>
        </div>
        <h2 class="text-xl font-semibold text-chatgpt-text mb-2">How can I help you today?</h2>
        <p class="text-chatgpt-text-secondary max-w-md">
          Start a conversation with me. I can help you with questions, get support, and much more.
        </p>
      </div>

      <div v-for="message in messages" :key="message.id" class="flex flex-col">
        <!-- User Message -->
        <div v-if="message.role === 'user'" class="flex justify-end mb-2">
          <div class="max-w-3xl">
            <div class="bg-chatgpt-accent rounded-2xl rounded-br-md px-4 py-3 ml-12">
              <p class="text-white text-sm leading-relaxed">{{ message.content }}</p>
            </div>
            <div class="flex justify-end mt-1 mr-2">
              <span class="text-xs text-chatgpt-text-secondary">{{ formatTime(message.timestamp) }}</span>
            </div>
          </div>
        </div>

        <!-- Assistant Message -->
        <div v-else class="flex justify-start mb-2">
          <div class="flex items-start space-x-3 max-w-3xl">
            <div class="w-8 h-8 bg-chatgpt-accent rounded-full flex items-center justify-center flex-shrink-0 mt-1">
              <span class="text-xs font-semibold text-white">AI</span>
            </div>
            <div class="flex-1">
              <div class="bg-chatgpt-assistant rounded-2xl rounded-bl-md px-4 py-3 mr-12">
                <p class="text-chatgpt-text text-sm leading-relaxed whitespace-pre-wrap">{{ message.content }}</p>
              </div>
              <div class="flex items-center space-x-2 mt-1 ml-4">
                <span class="text-xs text-chatgpt-text-secondary">{{ formatTime(message.timestamp) }}</span>
                <button class="p-1 hover:bg-chatgpt-border rounded transition-colors opacity-0 group-hover:opacity-100">
                  <svg class="w-4 h-4 text-chatgpt-text-secondary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
                  </svg>
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Typing Indicator -->
      <div v-if="isProcessing" class="flex justify-start">
        <div class="flex items-start space-x-3 max-w-3xl">
          <div class="w-8 h-8 bg-chatgpt-accent rounded-full flex items-center justify-center flex-shrink-0 mt-1">
            <span class="text-xs font-semibold text-white">AI</span>
          </div>
          <div class="flex-1">
            <div class="bg-chatgpt-assistant rounded-2xl rounded-bl-md px-4 py-3 mr-12">
              <div class="flex items-center space-x-1">
                <div class="w-2 h-2 bg-chatgpt-text-secondary rounded-full animate-pulse-slow"></div>
                <div class="w-2 h-2 bg-chatgpt-text-secondary rounded-full animate-pulse-slow" style="animation-delay: 0.2s"></div>
                <div class="w-2 h-2 bg-chatgpt-text-secondary rounded-full animate-pulse-slow" style="animation-delay: 0.4s"></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Input Area -->
    <div class="border-t border-chatgpt-border bg-chatgpt-surface p-4">
      <div class="max-w-4xl mx-auto">
        <div class="relative flex items-end space-x-3 bg-chatgpt-bg rounded-2xl border border-chatgpt-border focus-within:border-chatgpt-accent transition-colors">
          <div class="flex-1 p-3">
            <textarea
              ref="textareaRef"
              v-model="newMessage"
              @keydown="handleKeyPress"
              @input="adjustTextareaHeight"
              placeholder="Message our AI Assistant..."
              class="w-full bg-transparent text-chatgpt-text placeholder-chatgpt-text-secondary resize-none outline-none text-sm leading-relaxed min-h-[24px] max-h-32 overflow-hidden"
              rows="1"
              :disabled="isProcessing"
            />
          </div>
            <p>{{isProcessing}}</p>
          <div class="flex items-center space-x-2 p-2">
            <button
              @click="sendMessage"
              :disabled="isProcessing || !newMessage.trim()"
              class="p-2 bg-chatgpt-accent text-white rounded-lg hover:bg-red-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              title="Send message"
            >
              <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
              </svg>
            </button>
          </div>
        </div>
        <p class="text-xs text-chatgpt-text-secondary mt-2 text-center">
          Universidade do Minho - Keep Solution
        </p>
      </div>
    </div>
  </div>
</template>