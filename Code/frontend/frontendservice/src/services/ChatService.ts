import { io, Socket } from 'socket.io-client';

/**
 * Message - Represents a single chat message
 */
export interface Message {
  id: string;
  content: string;
  role: 'user' | 'assistant';
  timestamp: Date;
  isTyping?: boolean;
}

/**
 * ChatResponse - Represents the result of adding a user message.
 */
export interface ChatResponse {
  message?: Message; // The user message that was added
  success: boolean;
  error?: string;
}

/**
 * Chat Service - Manages chat operations via Socket.IO
 *
 * This service connects to the Socket.IO backend, sends user prompts,
 * and listens for 'result', 'status_update', and 'error' events.
 *
 * It provides callbacks for the UI to subscribe to:
 * - onMessageAdded: Fired when a new message (user, AI, or system) is added.
 * - onMessageUpdated: Fired when a message (e.g., a 'typing' indicator) is updated.
 * - onProcessingStateChanged: Fired when the AI starts or stops "thinking".
 * - onConnectionStateChanged: Fired on socket connect/disconnect.
 */
export class ChatService {
  private messages: Message[] = [];
  private socket: Socket;
  private isProcessing = false;
  private conversationId: string | null = null;
  private socketId: string | null = null;

  // --- "Thinking" message cycling ---
  private thinkingMessages = [
    'Thinking...',
    'Processing your request...',
    'Consulting agents...',
    'Resolving Koha...',
    'Checking Redmine...',
    'Almost there...',
  ];
  private thinkingInterval: any = null;
  private currentTypingMessage: Message | null = null;
  private processingTimeout: any = null; // To handle request timeouts

  // --- Public Callbacks for UI ---
  public onMessageAdded: (message: Message) => void = () => {};
  public onMessageUpdated: (message: Message) => void = () => {};
  public onProcessingStateChanged: (isProcessing: boolean) => void = () => {};
  public onConnectionStateChanged: (isConnected: boolean) => void = () => {};
  public onChatCleared: () => void = () => {};

  /**
   * Initializes the chat service and connects to the Socket.IO server.
   * @param serverUrl The URL of the Socket.IO server (e.g., 'http://localhost:5001')
   */
  constructor(private serverUrl: string = 'http://localhost:5001') {
    this.socket = io(this.serverUrl, {
      transports: ['websocket', 'polling'],
    });
    this.initializeSocketListeners();
    this.initializeChat();
  }

  /**
   * Sets up all Socket.IO event listeners.
   */
  private initializeSocketListeners(): void {
    this.socket.on('connect', () => {
      this.socketId = this.socket.id;
      console.log('Connected to server with ID:', this.socketId);
      this.onConnectionStateChanged(true);
    });

    this.socket.on('connect_error', (error: any) => {
      console.error('Socket connection error:', error);
    });

    this.socket.on('disconnect', (reason: string) => {
      console.log('Disconnected from server:', reason);
      this.onConnectionStateChanged(false);
      this.stopProcessing(); // Clear processing state on disconnect
      this.addLocalMessage(
        'You have been disconnected. Please refresh to reconnect.',
        'assistant',
        true // Add as system message, don't show "AI" bubble
      );
    });

    /**
     * Handles the 'result' event from the server (successful AI response).
     */
    this.socket.on(
      'result',
      (data: {
        message: string;
        conversationId: string;
        messageId: string;
      }) => {
        console.log('Received result:', data);
        this.conversationId = data.conversationId;
        this.stopProcessing();

        if (this.currentTypingMessage) {
          this.currentTypingMessage.isTyping = false;
          this.currentTypingMessage.content = data.message;
          this.currentTypingMessage.timestamp = new Date();
          this.onMessageUpdated(this.currentTypingMessage);
          this.currentTypingMessage = null;
        } else {
          this.addLocalMessage(data.message, 'assistant');
        }
      }
    );

    /**
     * Handles 'status_update' events from the server
     */
    this.socket.on('status_update', (data: { message: string }) => {
      console.log('Received status update:', data);
      if (this.currentTypingMessage) {
        this.currentTypingMessage.content = data.message;
        this.onMessageUpdated(this.currentTypingMessage);
        // Reset the "thinking" message cycle
        this.startThinkingCycle(false);
      }
    });

    /**
     * Handles the 'error' event from the server.
     */
    this.socket.on(
      'error',
      (data: {
        message: string;
        conversationId: string;
        messageId: string;
      }) => {
        console.error('Received error:', data);
        this.conversationId = data.conversationId;
        this.stopProcessing();

        const errorContent = data.message || 'Sorry, an unknown error occurred.';

        if (this.currentTypingMessage) {
          this.currentTypingMessage.isTyping = false;
          this.currentTypingMessage.content = errorContent;
          this.currentTypingMessage.timestamp = new Date();
          this.onMessageUpdated(this.currentTypingMessage);
          this.currentTypingMessage = null;
        } else {
          this.addLocalMessage(errorContent, 'assistant');
        }
      }
    );
  }

  /**
   * Starts the "thinking" process and message cycling.
   */
  private startProcessing(): void {
    if (this.isProcessing) return;
    this.isProcessing = true;
    this.onProcessingStateChanged(true);

    // 1. Add the initial "typing" message
    this.currentTypingMessage = {
      id: this.generateId(),
      content: this.thinkingMessages[0],
      role: 'assistant',
      timestamp: new Date(),
      isTyping: true,
    };
    this.messages.push(this.currentTypingMessage);
    this.onMessageAdded(this.currentTypingMessage);

    // 2. Start cycling through messages
    this.startThinkingCycle(true);

    // 3. Start a 20-second timeout
    clearTimeout(this.processingTimeout);
    this.processingTimeout = setTimeout(() => {
      console.warn('Chat request timed out after 20 seconds.');
      if (!this.isProcessing) return; // Already stopped by a normal response

      this.stopProcessing(); // Stop intervals, set isProcessing to false

      // Update the "typing" message to show an error
      if (this.currentTypingMessage) {
        this.currentTypingMessage.isTyping = false;
        this.currentTypingMessage.content =
          'Sorry, the server is taking too long to respond. Please try again.';
        this.currentTypingMessage.timestamp = new Date();
        this.onMessageUpdated(this.currentTypingMessage);
        this.currentTypingMessage = null;
      }
    }, 20000); // 20 seconds
  }

  /**
   * Helper to start/reset the message cycling interval.
   */
  private startThinkingCycle(runImmediately: boolean): void {
    clearInterval(this.thinkingInterval);
    let index = 1;

    const updateMessage = () => {
      if (this.currentTypingMessage) {
        this.currentTypingMessage.content =
          this.thinkingMessages[index % this.thinkingMessages.length];
        this.onMessageUpdated(this.currentTypingMessage);
        index++;
      }
    };

    if (runImmediately) {
      updateMessage();
    }

    this.thinkingInterval = setInterval(updateMessage, 2500); // Cycle every 2.5s
  }

  /**
   * Stops the "thinking" process and clears intervals.
   */
  private stopProcessing(): void {
    // Clear the 20-second timeout timer, as we got a response (or error)
    clearTimeout(this.processingTimeout);
    this.processingTimeout = null;

    if (!this.isProcessing) return;
    this.isProcessing = false;
    this.onProcessingStateChanged(false);
    clearInterval(this.thinkingInterval);
    this.thinkingInterval = null;
  }

  /**
   * Adds a welcome message if the chat is empty.
   */
  private initializeChat(): void {
    if (this.messages.length === 0) {
      this.addLocalMessage(
        "Hello! I'm your AI assistant. How can I help you today?",
        'assistant'
      );
    }
  }

  /**
   * Adds a message to the chat log locally.
   */
  private addLocalMessage(
    content: string,
    role: 'assistant' | 'user',
    isSystem = false
  ): Message {
    const localMessage: Message = {
      id: this.generateId(),
      content,
      role,
      timestamp: new Date(),
      // Use isTyping as a flag for system messages to not show "AI" bubble
      isTyping: isSystem,
    };
    this.messages.push(localMessage);
    this.onMessageAdded(localMessage);
    return localMessage;
  }

  // --- Public API ---

  /**
   * Get all messages.
   */
  getMessages(): Message[] {
    return [...this.messages];
  }

  /**
   * Adds a user message and sends it to the server.
   * This is no longer async and does not wait for an AI response.
   */
  addUserMessage(content: string): ChatResponse {
    if (!content.trim()) {
      return { success: false, error: 'Message content cannot be empty' };
    }
    if (this.isProcessing) {
      return {
        success: false,
        error: 'Please wait for the previous response to complete.',
      };
    }
    if (!this.socket.connected) {
      return { success: false, error: 'Not connected to the chat server.' };
    }

    // 1. Add the user's message locally
    const userMessage = this.addLocalMessage(content.trim(), 'user');

    // 2. Start the "processing" state
    this.startProcessing();

    // 3. Emit the 'prompt' event to the server.
    try {
      console.log('Emitting prompt event:', { prompt: userMessage.content });
      this.socket.emit('prompt', { prompt: userMessage.content });
    } catch (error) {
      this.stopProcessing();
      const err = error instanceof Error ? error.message : 'Socket emit error';
      this.addLocalMessage(`Error sending message: ${err}`, 'assistant', true);
      return { success: false, error: err };
    }

    return { message: userMessage, success: true };
  }

  /**
   * Clear all messages from the chat.
   */
  clearMessages(): void {
    this.messages = [];
    this.onChatCleared();
    this.initializeChat();
  }

  /**
   * Get the total number of messages.
   */
  getMessageCount(): number {
    return this.messages.length;
  }

  /**
   * Check if the service is currently waiting for an AI response.
   */
  isCurrentlyProcessing(): boolean {
    return this.isProcessing;
  }

  /**
   * Disconnects the socket client.
   */
  disconnect(): void {
    this.socket.disconnect();
  }

  /**
   * Generate a simple unique ID for messages.
   */
  private generateId(): string {
    return `msg_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
  }
}
