<script setup lang="ts">
// Handle image error
const handleImageError = (event: Event) => {
  const target = event.target as HTMLImageElement
  const fallback = target.nextElementSibling as HTMLElement
  if (target) target.style.display = 'none'
  if (fallback) fallback.style.display = 'flex'
}
</script>

<template>
  <div class="min-h-screen bg-chatgpt-bg text-chatgpt-text flex items-center justify-center p-4">
    <div class="max-w-2xl w-full">
      <!-- Header -->
      <div class="text-center mb-8">
        <div class="w-16 h-16 bg-chatgpt-bg-light rounded-full flex items-center justify-center mx-auto mb-4 overflow-hidden border border-chatgpt-border">
          <img 
            src="/src/assets/logo.svg" 
            alt="AI Assistant Logo" 
            class="w-full h-full object-cover"
            @error="handleImageError"
          />
          <div class="w-full h-full bg-chatgpt-accent rounded-full flex items-center justify-center" style="display: none;">
            <span class="text-xl font-bold text-white">AI</span>
          </div>
        </div>
        <h1 class="text-3xl font-bold text-chatgpt-text mb-2">About AI Chat</h1>
        <p class="text-chatgpt-text-secondary">
          A ChatGPT-style interface designed to communicate with an AI agent
        </p>
      </div>

      <!-- Features Card -->
      <div class="bg-chatgpt-surface border border-chatgpt-border rounded-2xl p-6 mb-6">
        <h2 class="text-xl font-semibold text-chatgpt-text mb-4">Features</h2>
        <div class="grid gap-4">
          <div class="flex items-start space-x-3">
            <div class="w-6 h-6 bg-chatgpt-accent rounded-full flex items-center justify-center flex-shrink-0 mt-0.5">
              <svg class="w-3 h-3 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
              </svg>
            </div>
            <div>
              <h3 class="font-medium text-chatgpt-text">Real-time Chat Interface</h3>
              <p class="text-sm text-chatgpt-text-secondary">Instant messaging with smooth animations and typing indicators</p>
            </div>
          </div>
          
          <div class="flex items-start space-x-3">
            <div class="w-6 h-6 bg-chatgpt-accent rounded-full flex items-center justify-center flex-shrink-0 mt-0.5">
              <svg class="w-3 h-3 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
              </svg>
            </div>
            <div>
              <h3 class="font-medium text-chatgpt-text">Intelligent AI Responses</h3>
              <p class="text-sm text-chatgpt-text-secondary">Context-aware responses with keyword detection and natural conversation flow</p>
            </div>
          </div>
          
          <div class="flex items-start space-x-3">
            <div class="w-6 h-6 bg-chatgpt-accent rounded-full flex items-center justify-center flex-shrink-0 mt-0.5">
              <svg class="w-3 h-3 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
              </svg>
            </div>
            <div>
              <h3 class="font-medium text-chatgpt-text">Modern Design</h3>
              <p class="text-sm text-chatgpt-text-secondary">ChatGPT-inspired UI with Tailwind CSS and responsive design</p>
            </div>
          </div>
          
          <div class="flex items-start space-x-3">
            <div class="w-6 h-6 bg-chatgpt-accent rounded-full flex items-center justify-center flex-shrink-0 mt-0.5">
              <svg class="w-3 h-3 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
              </svg>
            </div>
            <div>
              <h3 class="font-medium text-chatgpt-text">SOLID Architecture</h3>
              <p class="text-sm text-chatgpt-text-secondary">Clean code following SOLID principles with proper separation of concerns</p>
            </div>
          </div>
        </div>
      </div>

      <!-- Technical Details -->
      <div class="bg-chatgpt-surface border border-chatgpt-border rounded-2xl p-6">
        <h2 class="text-xl font-semibold text-chatgpt-text mb-4">Technical Stack</h2>
        <div class="grid grid-cols-2 gap-4 text-sm">
          <div>
            <h3 class="font-medium text-chatgpt-text mb-2">Frontend</h3>
            <ul class="space-y-1 text-chatgpt-text-secondary">
              <li>• Vue 3 + TypeScript</li>
              <li>• Tailwind CSS</li>
              <li>• Composition API</li>
              <li>• Vue Router</li>
            </ul>
          </div>
          <div>
            <h3 class="font-medium text-chatgpt-text mb-2">Architecture</h3>
            <ul class="space-y-1 text-chatgpt-text-secondary">
              <li>• Service Layer Pattern</li>
              <li>• SOLID Principles</li>
              <li>• DRY Code Structure</li>
              <li>• Mock AI Provider</li>
            </ul>
          </div>
        </div>
      </div>

      <!-- Navigation -->
      <div class="text-center mt-8">
        <router-link
          to="/"
          class="inline-flex items-center space-x-2 bg-chatgpt-accent text-white px-6 py-3 rounded-lg hover:bg-green-600 transition-colors"
        >
          <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
          </svg>
          <span>Start Chatting</span>
        </router-link>
      </div>
    </div>
  </div>
</template>
