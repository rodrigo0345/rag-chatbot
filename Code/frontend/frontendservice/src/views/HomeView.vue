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

// --- STATE: For tracking open context dropdowns ---
const openContexts = ref(new Set<string>());

// --- NEW STATE: For evaluation stats ---
const statsCount = ref<number>(0);
const statsMedian = ref<number | null>(null);
// --- END NEW STATE ---

// --- NEW METHOD: Fetch stats from service ---
const fetchStats = async () => {
  try {
    const stats = await chatService.getEvaluationStats();
    statsCount.value = stats.count;
    statsMedian.value = stats.median;
  } catch (error) {
    console.error("Error fetching stats:", error);
    // Reset on error
    statsCount.value = 0;
    statsMedian.value = null;
  }
};
// --- END NEW METHOD ---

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
    openContexts.value.clear(); // Clear the context set on chat clear
  };

  // 3. Scroll to bottom on initial load
  scrollToBottom();

  // 4. --- MODIFICATION: Fetch initial stats ---
  fetchStats();
});

// --- UI Methods ---

const sendMessage = () => {
  const content = newMessage.value.trim();
  if (!content || isProcessing.value || !isConnected.value) return;

  // Clear input
  newMessage.value = '';
  adjustTextareaHeight();

  // Call the service.
  const response = chatService.addUserMessage(content);

  if (!response.success) {
    // Handle synchronous errors (e.g., "already processing")
    console.error('Error sending message:', response.error);
    newMessage.value = content;
  }
};

// --- MODIFICATION: Make async and add stats refresh ---
const rateMessage = async (message: Message, rating: number) => {
  if (!message.serverId) {
    console.error('Cannot rate message: missing serverId');
    return;
  }
  // Call the service with the new number rating (1-5)
  await chatService.rateMessage(message.id, message.serverId, rating);

  // Refresh stats after rating
  fetchStats();
};
// --- END MODIFICATION ---

// --- Toggle context visibility for a message ---
const toggleContext = (messageId: string) => {
  if (openContexts.value.has(messageId)) {
    openContexts.value.delete(messageId);
  } else {
    openContexts.value.add(messageId);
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
    textareaRef.value.style.height = `${Math.min(
      Math.max(scrollHeight, 24),
      128
    )}px`;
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
  <div class="flex flex-col h-screen bg-gray-50">
    <div
      class="flex items-center justify-between px-4 py-3 bg-white border-b border-chatgpt-border shadow-md"
    >
      <div class="flex items-center justify-between max-w-6xl w-full mx-auto">
        <div class="flex items-center space-x-3">
          <div>
            <h1 class="text-lg font-semibold text-chatgpt-text">
              Keep Solution Chatbot
            </h1>
            <p class="text-sm text-chatgpt-text-secondary flex items-center space-x-2">
              <span>
                <span
                  v-if="isConnected"
                  class="inline-block w-2 h-2 bg-green-500 rounded-full mr-1.5"
                ></span>
                <span
                  v-if="!isConnected"
                  class="inline-block w-2 h-2 bg-red-500 rounded-full mr-1.5"
                ></span>
                <span v-if="isProcessing">Processing...</span>
                <span v-else-if="isConnected">Online</span>
                <span v-else>Disconnected</span>
              </span>

              <span v-if="statsCount > 0" class="flex items-center space-x-1">
                <span class="text-gray-400">|</span>
                <svg class="w-4 h-4 text-yellow-400" viewBox="0 0 20 20" fill="currentColor">
                  <path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z" />
                </svg>
                <span :title="`Median Rating: ${statsMedian}`">{{ statsMedian?.toFixed(1) ?? 'N/A' }}</span>
                <span class="text-gray-400" :title="`${statsCount} total ratings`">({{ statsCount }})</span>
              </span>
            </p>
            </div>
        </div>
      </div>
    </div>

    <div
      ref="messagesContainer"
      class="flex-1 overflow-y-auto chatgpt-scrollbar px-4 py-6 space-y-6 max-w-6xl w-full mx-auto"
    >
      <div
        v-for="message in messages"
        :key="message.id"
        class="flex flex-col group"
      >
        <div v-if="message.role === 'user'" class="flex justify-end mb-2">
          <div class="flex items-start">
            <div class="flex-1">
              <div
                class="bg-blue-600 rounded-2xl rounded-br-md px-4 py-3 ml-12"
              >
                <p
                  class="text-white text-sm leading-relaxed whitespace-pre-wrap"
                >
                  {{ message.content }}
                </p>
              </div>
              <div class="flex justify-end items-center space-x-2 mt-1 mr-4">
                <span class="text-xs text-chatgpt-text-secondary">{{
                  formatTime(message.timestamp)
                }}</span>
              </div>
            </div>
            <div
              class="w-8 h-8 bg-chatgpt-accent rounded-full flex items-center justify-center flex-shrink-0 ml-3 mt-1"
            >
              <span class="text-xs font-semibold text-white">You</span>
            </div>
          </div>
        </div>

        <div
          v-else-if="message.role === 'assistant'"
          class="flex justify-start mb-2"
        >
          <div
            v-if="message.isTyping && !isProcessing"
            class="w-full text-center text-xs text-chatgpt-text-secondary"
          >
            {{ message.content }}
          </div>

          <div
            v-else-if="!message.isTyping"
            class="flex items-start space-x-3"
          >
            <div
              class="w-8 h-8 bg-chatgpt-accent rounded-full flex items-center justify-center flex-shrink-0 mt-1"
            >
              <span class="text-xs font-semibold text-white">AI</span>
            </div>
            <div class="flex-1">
              <div
                class="bg-white rounded-2xl rounded-bl-md px-4 py-3 mr-12"
              >
                <p
                  class="text-chatgpt-text text-sm leading-relaxed whitespace-pre-wrap"
                >
                  {{ message.content }}
                </p>

                <div
                  v-if="message.context"
                  class="mt-3 pt-3 border-t border-chatgpt-border/50"
                >
                  <button
                    @click="toggleContext(message.id)"
                    class="flex items-center justify-between w-full text-xs font-medium text-chatgpt-text-secondary hover:text-chatgpt-text"
                  >
                    <span>{{
                      openContexts.has(message.id)
                        ? 'Hide Sources'
                        : 'Show Sources'
                    }}</span>
                    <svg
                      class="w-3 h-3 transition-transform"
                      :class="{ 'rotate-180': openContexts.has(message.id) }"
                      fill="none"
                      viewBox="0 0 24 24"
                      stroke="currentColor"
                    >
                      <path
                        stroke-linecap="round"
                        stroke-linejoin="round"
                        stroke-width="3"
                        d="M19 9l-7 7-7-7"
                      />
                    </svg>
                  </button>
                  <div
                    v-if="openContexts.has(message.id)"
                    class="mt-2 p-3 bg-gray-100 rounded-lg overflow-x-auto chatgpt-scrollbar"
                  >
                    <p
                      class="text-xs text-chatgpt-text/80 whitespace-pre-wrap"
                    >
                      {{ message.context }}
                    </p>
                  </div>
                </div>
                </div>
              <div class="flex items-center space-x-2 mt-1 ml-4">
                <span class="text-xs text-chatgpt-text-secondary">{{
                  formatTime(message.timestamp)
                }}</span>

                <template v-if="message.serverId">
                  <div class="flex items-center space-x-0.5">
                    <button
                      v-for="n in 5"
                      :key="n"
                      @click="rateMessage(message, n)"
                      class="p-0.5 rounded-md hover:bg-chatgpt-border group"
                      :title="`Rate ${n} star${n > 1 ? 's' : ''}`"
                    >
                      <svg
                        v-if="message.rating && n <= message.rating"
                        class="w-4 h-4 text-yellow-400"
                        viewBox="0 0 20 20"
                        fill="currentColor"
                      >
                        <path
                          d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z"
                        />
                      </svg>
                      <svg
                        v-else
                        class="w-4 h-4 text-chatgpt-text-secondary group-hover:text-yellow-400"
                        fill="none"
                        viewBox="0 0 20 20"
                        stroke="currentColor"
                      >
                        <path
                          stroke-linecap="round"
                          stroke-linejoin="round"
                          stroke-width="1.5"
                          d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z"
                        />
                      </svg>
                    </button>
                  </div>
                </template>
              </div>
            </div>
          </div>

          <div
            v-else-if="message.isTyping && isProcessing"
            class="flex items-start space-x-3"
          >
            <div
              class="w-8 h-8 bg-chatgpt-accent rounded-full flex items-center justify-center flex-shrink-0 mt-1"
            >
              <span class="text-xs font-semibold text-white">AI</span>
            </div>
            <div class="flex-1">
              <div
                class="bg-white rounded-2xl rounded-bl-md px-4 py-3 mr-12 min-w-[100px]"
              >
                <div class="flex items-center space-x-2">
                  <p
                    class="text-chatgpt-text text-sm leading-relaxed whitespace-pre-wrap"
                  >
                    {{ message.content }}
                  </p>
                  <div
                    class="w-2 h-2 bg-chatgpt-text-secondary rounded-full animate-pulse-slow"
                  ></div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="border-t border-gray-200 bg-white p-4 shadow-[0_-2px_10px_rgba(0,0,0,0.04)]">
      <div
        class="flex items-end space-x-3 max-w-6xl w-full mx-auto"
      >
        <textarea
          ref="textareaRef"
          v-model="newMessage"
          @keydown="handleKeyPress"
          @input="adjustTextareaHeight"
          rows="1"
          placeholder="Type your message..."
          class="flex-1 p-2.5 bg-white border border-gray-300 rounded-lg shadow-sm text-sm text-chatgpt-text placeholder-chatgpt-text-secondary resize-none chatgpt-scrollbar focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
          style="min-height: 24px; max-height: 128px; line-height: 1.5rem"
        ></textarea>
        <button
          @click="sendMessage"
          :disabled="isProcessing || !newMessage.trim() || !isConnected"
          class="w-10 h-10 flex-shrink-0 flex items-center justify-center rounded-full transition-colors"
          :class="{
            'bg-blue-600 text-white hover:bg-blue-700':
              newMessage.trim() && !isProcessing && isConnected,
            'bg-gray-200 text-gray-400 cursor-not-allowed':
              !newMessage.trim() || isProcessing || !isConnected,
          }"
        >
          <svg
            class="w-5 h-5"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
            xmlns="http://www.w3.org/2000/svg"
          >
            <path
              v-if="!isProcessing"
              stroke-linecap="round"
              stroke-linejoin="round"
              stroke-width="2"
              d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8"
            ></path>
            <path
              v-if="isProcessing"
              stroke-linecap="round"
              stroke-linejoin="round"
              stroke-width="2"
              d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9H4V4m.582 8.582l15.356 2M4.582 15H4v5h5M4.582 15l15.356-2m-15.356-2H20v-5h-5"
            ></path>
          </svg>
        </button>
      </div>
    </div>
    </div>
</template>
