import { io, Socket } from 'socket.io-client';

/**
 * Message - Represents a single chat message
 */
export interface Message {
  id: string; // Client-side unique ID
  serverId?: string; // Server-side unique ID (for rating)
  content: string;
  context?: string | null; // For collapsible sources/context
  role: 'user' | 'assistant';
  timestamp: Date;
  isTyping?: boolean;
  rating?: number | null; // UI state for rating
}

/**
 * ChatResponse - Represents the result of adding a user message.
 */
export interface ChatResponse {
  message?: Message; // The user message that was added
  success: boolean;
  error?: string;
}

// --- NEW INTERFACE ---
/**
 * EvaluationStats - Represents the stats from the /stats endpoint
 */
export interface EvaluationStats {
  count: number;
  median: number | null;
}
// --- END NEW INTERFACE ---

/**
 * Chat Service - Manages chat operations via Socket.IO
 */
export class ChatService {
  private messages: Message[] = [];
  private socket: Socket;
  private isProcessing = false;
  private conversationId: string | null = null;
  private socketId: string | null = null;

  // --- State for the "in-progress" message ---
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
      this.conversationId = this.socket.id; // Use socketId as default conversationId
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

        // --- Parse message for context ---
        const [content, context] = this.parseMessageAndContext(data.message);

        if (this.currentTypingMessage) {
          this.currentTypingMessage.isTyping = false;
          // --- Assign parsed content and context ---
          this.currentTypingMessage.content = content;
          this.currentTypingMessage.context = context;
          this.currentTypingMessage.timestamp = new Date();
          // --- This is where the serverId is set ---
          this.currentTypingMessage.serverId = data.messageId;
          this.onMessageUpdated(this.currentTypingMessage);
          this.currentTypingMessage = null;
        } else {
          // Fallback: add a new message if "typing" one doesn't exist
          this.addLocalMessage(content, 'assistant', false, data.messageId, context);
        }
      }
    );

    /**
     * Handles 'progress' events from the server
     */
    this.socket.on(
      'progress',
      (data: { message: string; stage: string; messageId: string }) => {
        console.log('Received progress:', data);
        if (this.currentTypingMessage) {
          // Update the content of the "typing" bubble with the real message
          // We don't parse context here, only on the final 'result'
          this.currentTypingMessage.content = data.message;
          this.onMessageUpdated(this.currentTypingMessage);
        }
      }
    );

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
        // --- Parse error message for context ---
        const [content, context] = this.parseMessageAndContext(errorContent);

        if (this.currentTypingMessage) {
          this.currentTypingMessage.isTyping = false;
          // --- Assign parsed content and context ---
          this.currentTypingMessage.content = content;
          this.currentTypingMessage.context = context;
          this.currentTypingMessage.timestamp = new Date();
          this.currentTypingMessage.serverId = data.messageId;
          this.onMessageUpdated(this.currentTypingMessage);
          this.currentTypingMessage = null;
        } else {
          // Fallback
          this.addLocalMessage(content, 'assistant', false, data.messageId, context);
        }
      }
    );
  }

  /**
   * --- Parses a message string for content and context ---
   * Splits the message by "\n\nSources:" or "\n\nContext:"
   */
  private parseMessageAndContext(fullMessage: string): [string, string | null] {
    // Regex looks for \n\n followed by "Sources:" or "Context:" (case-insensitive)
    // (.*?) captures the main content (non-greedy)
    // (.*) captures the context (greedy)
    // 's' flag makes '.' match newline characters
    const regex = /(.*?)(?:\n\n(?:Sources|Context):)(.*)/is;
    const match = fullMessage.match(regex);

    if (match) {
      // match[1] is the content, match[2] is the context
      return [match[1].trim(), match[2].trim()];
    }

    // No context found
    return [fullMessage, null];
  }

  /**
   * --- Simplified "thinking" process ---
   */
  private startProcessing(): void {
    if (this.isProcessing) return;
    this.isProcessing = true;
    this.onProcessingStateChanged(true);

    // 1. Add the initial "typing" message
    this.currentTypingMessage = {
      id: this.generateId(),
      content: 'Contacting assistant...', // Simple initial message
      context: null, // Typing message has no context
      role: 'assistant',
      timestamp: new Date(),
      isTyping: true,
      rating: null,
    };
    this.messages.push(this.currentTypingMessage);
    this.onMessageAdded(this.currentTypingMessage);

    // 2. Start a 60-second timeout (to match backend)
    clearTimeout(this.processingTimeout);
    this.processingTimeout = setTimeout(() => {
      console.warn('Chat request timed out after 60 seconds.');
      if (!this.isProcessing) return; // Already stopped by a normal response

      this.stopProcessing(); // Stop intervals, set isProcessing to false

      // Update the "typing" message to show an error
      if (this.currentTypingMessage) {
        this.currentTypingMessage.isTyping = false;
        this.currentTypingMessage.content =
          'Sorry, the request timed out. Please try again.';
        this.currentTypingMessage.context = null; // Error has no context
        this.currentTypingMessage.timestamp = new Date();
        this.onMessageUpdated(this.currentTypingMessage);
        this.currentTypingMessage = null;
      }
    }, 60000); // 60 seconds
  }

  /**
   * --- Stops the "thinking" process ---
   */
  private stopProcessing(): void {
    // Clear the 60-second timeout timer
    clearTimeout(this.processingTimeout);
    this.processingTimeout = null;

    if (!this.isProcessing) return;
    this.isProcessing = false;
    this.onProcessingStateChanged(false);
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
   * --- Adds a message to the chat log locally ---
   * Now accepts an optional context.
   */
  private addLocalMessage(
    content: string,
    role: 'assistant' | 'user',
    isSystem = false,
    serverId?: string, // Server's ID for this message
    context: string | null = null // Context for the message
  ): Message {
    const localMessage: Message = {
      id: this.generateId(),
      serverId: serverId,
      content,
      context: context, // Assign context
      role,
      timestamp: new Date(),
      // Use isTyping as a flag for system messages
      isTyping: isSystem,
      rating: null, // Default rating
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

    // 1. Add the user's message locally (user messages have no context)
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
   * --- Sends a rating (1-5) via HTTP PUT ---
   */
  public async rateMessage(
    messageId: string, // local client-side ID
    serverId: string, // server-side message ID
    rating: number // (1-5)
  ): Promise<void> {

    // 1. Find the message in our local list
    const message = this.messages.find((m) => m.id === messageId);
    if (!message) {
      console.error('Cannot rate message: local message not found.');
      return;
    }

    // 2. Determine new rating (allow toggling off)
    const oldRating = message.rating; // Store old rating for rollback
    const newRating = message.rating === rating ? null : rating;

    // 3. Update the UI optimistically (right away)
    message.rating = newRating;
    this.onMessageUpdated(message);

    // 4. Send the HTTP PUT request
    try {
      // Using a generic endpoint. Assumes your server handles PUT at this route.
      const response = await fetch(
        `${this.serverUrl}/rate_message`,
        {
          method: 'PUT',
          headers: {
            'Content-Type': 'application/json',
          },
          // --- BODY UPDATED ---
          body: JSON.stringify({
            message_id: serverId,
            evaluation: newRating,
            session_id: this.conversationId || this.socketId
          }),
        }
      );

      if (!response.ok) {
        // If the server returns an error, roll back the change
        throw new Error(`Server responded with ${response.status}`);
      }

      console.log(`Rating for ${serverId} successfully updated to ${newRating}`);
      // Success! The optimistic update was correct.

    } catch (error) {
      console.error('Failed to submit rating:', error);
      // --- Rollback on failure ---
      // Revert the message rating to its original state
      message.rating = oldRating;
      this.onMessageUpdated(message);
    }
  }

  // --- NEW METHOD ---
  /**
   * Fetches the evaluation stats from the /stats endpoint
   */
  public async getEvaluationStats(): Promise<EvaluationStats> {
    try {
      const response = await fetch(`${this.serverUrl}/stats`, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
        }
      });

      if (!response.ok) {
        throw new Error(`Server responded with ${response.status}`);
      }

      const data: EvaluationStats = await response.json();
      return data;

    } catch (error) {
      console.error('Failed to fetch evaluation stats:', error);
      // Return a default/empty state on error
      return { count: 0, median: null };
    }
  }
  // --- END NEW METHOD ---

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
