<script setup lang="ts">
import { ref, onMounted, nextTick, watch } from 'vue';
// Import the service, Message type, and NEW ChatSession type
import { ChatService, type Message, type ChatSession } from '@/services/ChatService';

// --- Service Initialization ---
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

// --- NEW STATE: For Session History ---
const sessions = ref<ChatSession[]>([]);
const activeSessionId = ref<string | null>(null);
const isReadOnly = ref<boolean>(false);
// --- END NEW STATE ---

// --- NEW STATE: For copy-to-clipboard feedback ---
const copiedMessageId = ref<string | null>(null);

// --- MODIFIED STATE: For File Attachments ---
const attachedFiles = ref<File[]>([]); // Changed to array
const fileInput = ref<HTMLInputElement | null>(null);
// --- END MODIFIED STATE ---

// --- NEW METHOD: Fetch stats from service ---
const fetchStats = async () => {
  try {
    const stats = await chatService.getEvaluationStats();
    statsCount.value = stats.count;
    statsMedian.value = stats.median;
  } catch (error) {
    console.error("Error fetching stats:", error);
    statsCount.value = 0;
    statsMedian.value = null;
  }
};

// --- NEW METHOD: Fetch all sessions ---
const fetchAllSessions = async () => {
  try {
    sessions.value = await chatService.getAllSessions();
  } catch (error) {
    console.error("Error fetching sessions:", error);
  }
};

// --- Lifecycle Hook (onMounted) ---
onMounted(() => {
  // 1. Load initial messages (will be welcome message)
  messages.value = chatService.getMessages();

  // 2. Subscribe to service callbacks
  chatService.onMessageAdded = (message) => {
    messages.value.push(message);
    scrollToBottom();
  };

  chatService.onMessageUpdated = (updatedMessage) => {
    const index = messages.value.findIndex((m) => m.id === updatedMessage.id);
    if (index !== -1) {
      messages.value[index] = updatedMessage;
      messages.value = [...messages.value];
    }
    scrollToBottom();
  };

  chatService.onProcessingStateChanged = (processingState) => {
    isProcessing.value = processingState;
  };

  chatService.onConnectionStateChanged = (connectionState) => {
    isConnected.value = connectionState;
    if (connectionState) {
      // When connected, fetch history and update active session
      fetchAllSessions();
      activeSessionId.value = chatService.getActiveSessionId();
    }
  };

  chatService.onChatCleared = () => {
    messages.value = [];
    openContexts.value.clear();
  };

  // --- NEW SUBSCRIPTIONS ---
  chatService.onReadOnlyStateChanged = (readOnlyState) => {
    isReadOnly.value = readOnlyState;
  };

  chatService.onActiveSessionChanged = (sessionId) => {
    activeSessionId.value = sessionId;
    if (sessionId && !sessions.value.find(s => s._id === sessionId)) {
      // If the new active session (from a new chat) isn't in our list,
      // refresh the list.
      fetchAllSessions();
    }
  };

  // --- ADDED: Handle real-time session creation ---
  chatService.onSessionCreated = (newSession) => {
    const existingIndex = sessions.value.findIndex(s => s._id === newSession._id);
    if (existingIndex !== -1) {
      // Session already exists, just update it (e.g., thumbnail)
      sessions.value[existingIndex] = newSession;
    } else {
      // New session, add it to the top of the list
      sessions.value.unshift(newSession);
    }
  };
  // --- END NEW SUBSCRIPTIONS ---

  // 3. Scroll to bottom
  scrollToBottom();

  // 4. Fetch initial stats and sessions
  fetchStats();
  fetchAllSessions();
});

// --- UI Methods ---

// --- MODIFIED: To handle multiple attachments ---
const sendMessage = async () => {
  const content = newMessage.value.trim();
  const hasFiles = attachedFiles.value.length > 0;

  // Must have content OR a file to send
  if ((!content && !hasFiles) || isProcessing.value || !isConnected.value) return;

  const filesToSend = [...attachedFiles.value]; // Store array copy

  // Clear UI first
  newMessage.value = '';
  attachedFiles.value = []; // Clear array
  if (fileInput.value) {
    fileInput.value.value = ''; // Reset file input
  }
  adjustTextareaHeight();

  // Send message and file array to service
  const response = await chatService.addUserMessage(content, filesToSend);

  if (!response.success) {
    console.error('Error sending message:', response.error);
    newMessage.value = content; // Put text back
    attachedFiles.value = filesToSend; // Put files back
  }
};
// --- END MODIFICATION ---

const rateMessage = async (message: Message, rating: number) => {
  if (!message.serverId) {
    console.error('Cannot rate message: missing serverId');
    return;
  }
  await chatService.rateMessage(message.id, message.serverId, rating);
  fetchStats(); // Refresh stats after rating
};

// --- NEW METHOD: Copy to clipboard ---
const copyToClipboard = (message: Message) => {
  const textToCopy = message.content;
  navigator.clipboard.writeText(textToCopy).then(() => {
    copiedMessageId.value = message.id; // Set the ID of the copied message
    setTimeout(() => {
      copiedMessageId.value = null; // Clear after 2 seconds
    }, 2000);
  }).catch(err => {
    console.error('Failed to copy message: ', err);
  });
};

const toggleContext = (messageId: string) => {
  if (openContexts.value.has(messageId)) {
    openContexts.value.delete(messageId);
  } else {
    openContexts.value.add(messageId);
  }
};

const handleKeyPress = (event: KeyboardEvent) => {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault();
    sendMessage();
  }
};

const adjustTextareaHeight = () => {
  if (textareaRef.value) {
    textareaRef.value.style.height = 'auto';
    const scrollHeight = textareaRef.value.scrollHeight;
    textareaRef.value.style.height = `${Math.min(
      Math.max(scrollHeight, 24),
      128
    )}px`;
  }
};

watch(newMessage, () => {
  nextTick(adjustTextareaHeight);
});

const scrollToBottom = async () => {
  await nextTick();
  if (messagesContainer.value) {
    messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight;
  }
};

const formatTime = (date: Date): string => {
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
};

// --- NEW SESSION METHODS ---
const handleNewChatClick = () => {
  chatService.startNewSession();
  // The service callbacks will update the UI
};

const handleSessionClick = async (sessionId: string) => {
  if (sessionId === activeSessionId.value) return; // Already viewing

  await chatService.loadSessionMessages(sessionId);
  messages.value = chatService.getMessages();
  scrollToBottom();
};

// Format session timestamp for display
const formatSessionTime = (isoDate: string) => {
  if (!isoDate) return '...'; // Guard clause for new sessions
  const date = new Date(isoDate);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  if (diffDays === 0) {
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  }
  if (diffDays < 7) {
    return date.toLocaleDateString([], { weekday: 'long' });
  }
  return date.toLocaleDateString();
};
// --- END NEW SESSION METHODS ---

// --- MODIFIED ATTACHMENT METHODS ---
const handleFileChange = (event: Event) => {
  const target = event.target as HTMLInputElement;
  if (target.files && target.files.length > 0) {
    // Add new files to the existing list
    attachedFiles.value = [...attachedFiles.value, ...Array.from(target.files)];
  }
  // Clear the input value so the user can select the same file again if they remove it
  if (fileInput.value) {
    fileInput.value.value = '';
  }
};

const triggerFileInput = () => {
  fileInput.value?.click();
};

// Remove a specific file from the preview list
const removeAttachment = (fileToRemove: File) => {
  attachedFiles.value = attachedFiles.value.filter(file => file !== fileToRemove);
  if (fileInput.value) {
    fileInput.value.value = '';
  }
};
// --- END MODIFIED ATTACHMENT METHODS ---

// Handle image error (no change)
const handleImageError = (event: Event) => {
  const target = event.target as HTMLImageElement;
  const fallback = target.nextElementSibling as HTMLElement;
  if (target) target.style.display = 'none';
  if (fallback) fallback.style.display = 'flex';
};
</script>

<template>
  <div class="flex h-screen w-full bg-gray-800 text-white">

    <aside class="w-64 flex-shrink-0 flex flex-col bg-gray-900 border-r border-gray-700">
      <div class="p-4 border-b border-gray-700">
        <button
          @click="handleNewChatClick"
          class="w-full flex items-center justify-center space-x-2 px-4 py-2.5 rounded-lg text-sm font-medium bg-blue-600 hover:bg-blue-700 transition-colors"
        >
          <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 4v16m8-8H4" />
          </svg>
          <span>New Chat</span>
        </button>
      </div>

      <nav class="flex-1 overflow-y-auto chatgpt-scrollbar p-4 space-y-2">
        <h2 class="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">
          Chat History
        </h2>
        <a
          v-for="session in sessions"
          :key="session._id"
          @click.prevent="handleSessionClick(session._id)"
          href="#"
          class="block w-full text-left px-3 py-2.5 rounded-lg text-sm truncate transition-colors"
          :class="{
            'bg-gray-700 text-white': session._id === activeSessionId,
            'text-gray-300 hover:bg-gray-800 hover:text-white': session._id !== activeSessionId,
          }"
        >
          <span class="font-medium block truncate" :title="session.thumbnail">{{ session.thumbnail || 'New Chat' }}</span>

          <span
            v-if="session.created_at"
            class="block text-xs text-gray-400 mt-0.5"
          >
            {{ formatSessionTime(session.created_at) }}
          </span>

        </a>
      </nav>
    </aside>

    <div class="flex-1 flex flex-col h-screen bg-gray-50">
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
                  <div v-if="message.attachmentNames && message.attachmentNames.length > 0" class="mb-2 space-y-1">
                    <div
                      v-for="name in message.attachmentNames"
                      :key="name"
                      class="p-2 bg-blue-500 rounded-md text-white text-sm flex items-center space-x-2"
                    >
                      <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-4 h-4 flex-shrink-0">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M18.375 12.739l-7.693 7.693a4.5 4.5 0 01-6.364-6.364l10.94-10.94A3.375 3.375 0 0119.5 7.372l-10.94 10.94a2.25 2.25 0 01-3.182-3.182l7.693-7.693a.75.75 0 011.06 1.06l-7.693 7.693a.75.75 0 001.06 1.06l10.94-10.94a1.875 1.875 0 10-2.652-2.652L6.83 12.739a3 3 0 004.243 4.243l7.693-7.693a.75.75 0 011.06-1.06l-7.693 7.693z" />
                      </svg>
                      <span class="truncate" :title="name">{{ name }}</span>
                    </div>
                  </div>
                  <p
                    v-if="message.content"
                    class="text-white text-sm leading-relaxed whitespace-pre-wrap"
                  >
                    {{ message.content }}
                  </p>
                </div>
                <div class="flex justify-end items-center space-x-2 mt-1 mr-4">
                  <button
                    @click="copyToClipboard(message)"
                    class="p-0.5 rounded-md hover:bg-chatgpt-border group"
                    :title="copiedMessageId === message.id ? 'Copied!' : 'Copy message'"
                  >
                    <svg v-if="copiedMessageId === message.id" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-4 h-4 text-green-500">
                      <path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5" />
                    </svg>
                    <svg v-else xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-4 h-4 text-chatgpt-text-secondary group-hover:text-chatgpt-text">
                      <path stroke-linecap="round" stroke-linejoin="round" d="M15.666 3.888A2.25 2.25 0 0013.5 2.25h-3c-1.03 0-1.9.693-2.166 1.638m7.332 0c.055.194.084.4.084.612v0a2.25 2.25 0 01-2.25 2.25H9A2.25 2.25 0 016.75 4.5v0c0-.212.03-.418.084-.612m7.332 0c.646.049 1.288.11 1.927.184 1.1.128 1.907 1.077 1.907 2.185V19.5a2.25 2.25 0 01-2.25 2.25H6.75A2.25 2.25 0 014.5 19.5V6.257c0-1.108.806-2.057 1.907-2.185a48.208 48.208 0 011.927-.184" />
                    </svg>
                  </button>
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

                  <button
                    @click="copyToClipboard(message)"
                    class="p-0.5 rounded-md hover:bg-chatgpt-border group"
                    :title="copiedMessageId === message.id ? 'Copied!' : 'Copy message'"
                  >
                    <svg v-if="copiedMessageId === message.id" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-4 h-4 text-green-500">
                      <path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5" />
                    </svg>
                    <svg v-else xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-4 h-4 text-chatgpt-text-secondary group-hover:text-chatgpt-text">
                      <path stroke-linecap="round" stroke-linejoin="round" d="M15.666 3.888A2.25 2.25 0 0013.5 2.25h-3c-1.03 0-1.9.693-2.166 1.638m7.332 0c.055.194.084.4.084.612v0a2.25 2.25 0 01-2.25 2.25H9A2.25 2.25 0 016.75 4.5v0c0-.212.03-.418.084-.612m7.332 0c.646.049 1.288.11 1.927.184 1.1.128 1.907 1.077 1.907 2.185V19.5a2.25 2.25 0 01-2.25 2.25H6.75A2.25 2.25 0 014.5 19.5V6.257c0-1.108.806-2.057 1.907-2.185a48.208 48.208 0 011.927-.184" />
                    </svg>
                  </button>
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

        <input
          type="file"
          ref="fileInput"
          @change="handleFileChange"
          class="hidden"
          accept="image/*,application/pdf,.doc,.docx,.xls,.xlsx,.txt,.csv"
          multiple />

        <div
          class="flex items-end space-x-3 max-w-6xl w-full mx-auto"
        >
          <button
            @click="triggerFileInput"
            :disabled="isProcessing || !isConnected"
            class="w-10 h-10 flex-shrink-0 flex items-center justify-center rounded-full transition-colors text-gray-500 hover:bg-gray-100 disabled:opacity-50"
            title="Attach file(s)"
          >
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-5 h-5">
              <path stroke-linecap="round" stroke-linejoin="round" d="M18.375 12.739l-7.693 7.693a4.5 4.5 0 01-6.364-6.364l10.94-10.94A3.375 3.375 0 0119.5 7.372l-10.94 10.94a2.25 2.25 0 01-3.182-3.182l7.693-7.693a.75.75 0 011.06 1.06l-7.693 7.693a.75.75 0 001.06 1.06l10.94-10.94a1.875 1.875 0 10-2.652-2.652L6.83 12.739a3 3 0 004.243 4.243l7.693-7.693a.75.75 0 011.06-1.06l-7.693 7.693z" />
            </svg>
          </button>

          <div class="flex-1 relative">

            <div
              v-if="attachedFiles.length > 0"
              class="absolute bottom-full left-0 w-full pb-2"
            >
              <div class="bg-gray-100 rounded-lg p-2 text-sm text-chatgpt-text shadow-sm max-h-32 overflow-y-auto space-y-1">
                <div
                  v-for="file in attachedFiles"
                  :key="file.name + file.lastModified"
                  class="flex items-center justify-between"
                >
                  <span class="truncate" :title="file.name">{{ file.name }}</span>
                  <button @click="removeAttachment(file)" class="p-1 rounded-full hover:bg-gray-200 flex-shrink-0">
                    <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-4 h-4">
                      <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
                    </svg>
                  </button>
                </div>
              </div>
            </div>
            <textarea
              ref="textareaRef"
              v-model="newMessage"
              @keydown="handleKeyPress"
              @input="adjustTextareaHeight"
              rows="1"

              placeholder="Type your message..."
              class="w-full flex-1 p-2.5 bg-white border border-gray-300 rounded-lg shadow-sm text-sm text-chatgpt-text placeholder-chatgpt-text-secondary resize-none chatgpt-scrollbar focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              style="min-height: 24px; max-height: 128px; line-height: 1.5rem"
              :disabled="isProcessing || !isConnected"
            ></textarea>
          </div>

          <button
            @click="sendMessage"
            :disabled="isProcessing || (!newMessage.trim() && attachedFiles.length === 0) || !isConnected"
            class="w-10 h-10 flex-shrink-0 flex items-center justify-center rounded-full transition-colors"

            :class="{
              'bg-blue-600 text-white hover:bg-blue-700':
                (newMessage.trim() || attachedFiles.length > 0) && !isProcessing && isConnected,
              'bg-gray-200 text-gray-400 cursor-not-allowed':
                (!newMessage.trim() && attachedFiles.length === 0) || isProcessing || !isConnected,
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

  </div>
</template>
