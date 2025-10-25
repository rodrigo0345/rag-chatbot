<script setup lang="ts">
import { ref, onMounted, nextTick, watch } from 'vue';
// We only import the service and Message type
import { ChatService, type Message } from '@/services/ChatService';

// --- Service Initialization ---
// Instantiate the service. It will connect automatically.
const chatService = new ChatService('http://localhost:5001');

// --- Reactive State ---
const messages = ref<Message[]>([]);
const newMessage = ref('');
const isProcessing = ref(false);
const isConnected = ref(false);
const messagesContainer = ref<HTMLElement | null>(null);
const textareaRef = ref<HTMLTextAreaElement | null>(null);

// --- Lifecycle Hook (onMounted) ---
onMounted(() => {
  // 1. Load initial messages from the service
  messages.value = chatService.getMessages();

  // 2. Subscribe to service callbacks to keep UI in sync
  chatService.onMessageAdded = (message) => {
    messages.value.push(message);
    scrollToBottom();
  };

  chatService.onMessageUpdated = (updatedMessage) => {
    const index = messages.value.findIndex((m) => m.id === updatedMessage.id);
    if (index !== -1) {
      messages.value[index] = updatedMessage;
      // Force reactivity if just the content changed
      messages.value = [...messages.value];
    }
    scrollToBottom();
  };

  chatService.onProcessingStateChanged = (processingState) => {
    isProcessing.value = processingState;
  };

  chatService.onConnectionStateChanged = (connectionState) => {
    isConnected.value = connectionState;
  };

  chatService.onChatCleared = () => {
    messages.value = [];
  };

  // 3. Scroll to bottom on initial load
  scrollToBottom();
});

// --- UI Methods ---

const sendMessage = () => {
  const content = newMessage.value.trim();
  if (!content || isProcessing.value || !isConnected.value) return;

  // Clear input
  newMessage.value = '';
  adjustTextareaHeight();

  // Call the service.
  // This is NO LONGER async. It just sends the message.
  // The service's callbacks will handle adding the user message
  // and the AI's "thinking" and "result" messages.
  const response = chatService.addUserMessage(content);

  if (!response.success) {
    // Handle synchronous errors (e.g., "already processing")
    // A more robust UI would show this error.
    console.error('Error sending message:', response.error);
    // You could add the error back to the input
    newMessage.value = content;
  }
};

// Handle enter key press
const handleKeyPress = (event: KeyboardEvent) => {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault();
    sendMessage();
  }
};

// Auto-resize textarea
const adjustTextareaHeight = () => {
  if (textareaRef.value) {
    textareaRef.value.style.height = 'auto'; // Reset height
    const scrollHeight = textareaRef.value.scrollHeight;
    // Set new height, respecting min (24px) and max (128px)
    textareaRef.value.style.height = `${Math.min(Math.max(scrollHeight, 24), 128)}px`;
  }
};

// Watch for changes in newMessage to adjust textarea height
watch(newMessage, () => {
  nextTick(adjustTextareaHeight);
});

// Scroll to bottom of messages
const scrollToBottom = async () => {
  await nextTick();
  if (messagesContainer.value) {
    messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight;
  }
};

// Format timestamp
const formatTime = (date: Date): string => {
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
};

// Clear chat
const clearChat = () => {
  chatService.clearMessages();
  // The onChatCleared and onMessageAdded callbacks
  // will automatically update the messages.value ref.
};

// Handle image error
const handleImageError = (event: Event) => {
  const target = event.target as HTMLImageElement;
  const fallback = target.nextElementSibling as HTMLElement;
  if (target) target.style.display = 'none';
  if (fallback) fallback.style.display = 'flex';
};
</script>

<template>
  <div class="flex flex-col h-screen bg-chatgpt-bg">
    <!-- Header -->
    <div
      class="flex items-center justify-between px-4 py-3 bg-chatgpt-surface border-b border-chatgpt-border"
    >
      <div class="flex items-center space-x-3">
        <div class="rounded-md flex items-center justify-center overflow-hidden">
          <img
            src="/src/assets/logo.png"
            alt="Keep Solution Chatbot"
            class="w-full h-full object-cover"
            @error="handleImageError"
          />
          <div
            class="w-full h-full bg-chatgpt-accent rounded-full flex items-center justify-center"
            style="display: none"
          >
            <span class="text-sm font-semibold text-white">AI</span>
          </div>
        </div>
        <div>
          <h1 class="text-lg font-semibold text-chatgpt-text">
            Keep Solution Chatbot
          </h1>
          <p class="text-sm text-chatgpt-text-secondary">
            <span
              v-if="isConnected"
              class="inline-block w-2 h-2 bg-green-500 rounded-full mr-1.5"
            ></span>
            <span
              v-if="!isConnected"
              class="inline-block w-2 h-2 bg-red-500 rounded-full mr-1.5"
            ></span>
            <span v-if="isProcessing">Thinking...</span>
            <span v-else-if="isConnected">Online</span>
            <span v-else>Disconnected</span>
          </p>
        </div>
      </div>
      <div class="flex items-center space-x-2">
        <button
          @click="clearChat"
          class="p-2 hover:bg-chatgpt-border rounded-lg transition-colors"
          title="New chat"
        >
          <svg
            class="w-5 h-5 text-chatgpt-text-secondary"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              stroke-linecap="round"
              stroke-linejoin="round"
              stroke-width="2"
              d="M12 4v16m8-8H4"
            />
          </svg>
        </button>
      </div>
    </div>

    <!-- Messages Container -->
    <div
      ref="messagesContainer"
      class="flex-1 overflow-y-auto chatgpt-scrollbar px-4 py-6 space-y-6"
    >
      <div
        v-if="messages.length === 0"
        class="flex flex-col items-center justify-center h-full text-center"
      >
        <!-- Empty state... -->
      </div>

      <div
        v-for="message in messages"
        :key="message.id"
        class="flex flex-col group"
      >
        <!-- User Message -->
        <div v-if="message.role === 'user'" class="flex justify-end mb-2">
          <div class="max-w-3xl">
            <div
              class="bg-chatgpt-accent rounded-2xl rounded-br-md px-4 py-3 ml-12"
            >
              <p class="text-white text-sm leading-relaxed">
                {{ message.content }}
              </p>
            </div>
            <div class="flex justify-end mt-1 mr-2">
              <span class="text-xs text-chatgpt-text-secondary">{{
                formatTime(message.timestamp)
              }}</span>
            </div>
          </div>
        </div>

        <!-- Assistant/System Message -->
        <div
          v-else-if="message.role === 'assistant'"
          class="flex justify-start mb-2"
        >
          <!-- System message (e.g., "Disconnected") -->
          <div
            v-if="message.isTyping && !isProcessing"
            class="w-full text-center text-xs text-chatgpt-text-secondary"
          >
            {{ message.content }}
          </div>

          <!-- AI Message (isTyping=false) -->
          <div
            v-else-if="!message.isTyping"
            class="flex items-start space-x-3 max-w-3xl"
          >
            <div
              class="w-8 h-8 bg-chatgpt-accent rounded-full flex items-center justify-center flex-shrink-0 mt-1"
            >
              <span class="text-xs font-semibold text-white">AI</span>
            </div>
            <div class="flex-1">
              <div
                class="bg-chatgpt-assistant rounded-2xl rounded-bl-md px-4 py-3 mr-12"
              >
                <p
                  class="text-chatgpt-text text-sm leading-relaxed whitespace-pre-wrap"
                >
                  {{ message.content }}
                </p>
              </div>
              <div class="flex items-center space-x-2 mt-1 ml-4">
                <span class="text-xs text-chatgpt-text-secondary">{{
                  formatTime(message.timestamp)
                }}</span>
                <!-- Removed copy button for simplicity -->
              </div>
            </div>
          </div>

          <!-- AI Typing Indicator (isTyping=true AND isProcessing=true) -->
          <div
            v-else-if="message.isTyping && isProcessing"
            class="flex items-start space-x-3 max-w-3xl"
          >
            <div
              class="w-8 h-8 bg-chatgpt-accent rounded-full flex items-center justify-center flex-shrink-0 mt-1"
            >
              <span class="text-xs font-semibold text-white">AI</span>
            </div>
            <div class="flex-1">
              <div
                class_exists_compiler_error="bg-chatgpt-assistant rounded-2xl rounded-bl-md px-4 py-3 mr-12"
                class="bg-chatgpt-assistant rounded-2xl rounded-bl-md px-4 py-3 mr-12 min-w-[100px]"
              >
                <!-- Static 3-dot pulse -->
                <p
                  v-if="!message.content.includes('...')"
                  class="text-chatgpt-text text-sm leading-relaxed whitespace-pre-wrap"
                >
                  {{ message.content }}
                </p>
                <div v-else class="flex items-center space-x-1 py-1.5">
                  <div
                    class="w-2 h-2 bg-chatgpt-text-secondary rounded-full animate-pulse-slow"
                  ></div>
                  <div
                    class="w-2 h-2 bg-chatgpt-text-secondary rounded-full animate-pulse-slow"
                    style="animation-delay: 0.2s"
                  ></div>
                  <div
                    class="w-2 h-2 bg-chatgpt-text-secondary rounded-full animate-pulse-slow"
                    style="animation-delay: 0.4s"
                  ></div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Input Area -->
    <div class="border-t border-chatgpt-border bg-chatgpt-surface p-4">
      <div class="max-w-4xl mx-auto">
        <div
          class="relative flex items-end space-x-3 bg-chatgpt-bg rounded-2xl border border-chatgpt-border focus-within:border-chatgpt-accent transition-colors"
          :class="{ 'opacity-50': isProcessing }"
        >
          <div class="flex-1 p-3">
            <textarea
              ref="textareaRef"
              v-model="newMessage"
              @keydown="handleKeyPress"
              @input="adjustTextareaHeight"
              placeholder="Message our AI Assistant..."
              class="w-full bg-transparent text-chatgpt-text placeholder-chatgpt-text-secondary resize-none outline-none text-sm leading-relaxed min-h-[24px] max-h-32"
              rows="1"
              :disabled="isProcessing || !isConnected"
            />
          </div>
          <div class="flex items-center space-x-2 p-2">
            <button
              @click="sendMessage"
              :disabled="newMessage.trim().length === 0 || isProcessing || !isConnected"
              class="p-2 bg-chatgpt-accent text-white rounded-lg hover:bg-red-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              title="Send message"
            >
              <svg
                class="w-5 h-5"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="2"
                  d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8"
                />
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
