/**
 * Socket.IO client library is required.
 * You can install it using: npm install socket.io-client
 * or include it from a CDN:
 * <script src="https://cdn.socket.io/4.7.5/socket.io.min.js"></script>
 */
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
 * Note: The AI response is no longer included here, as it arrives asynchronously.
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
 * and listens for 'result' and 'error' events to update the chat history.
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

  // --- Public Callbacks for UI ---
  public onMessageAdded: (message: Message) => void = () => {};
  public onMessageUpdated: (message: Message) => void = () => {};
  public onProcessingStateChanged: (isProcessing: boolean) => void = () => {};
  public onConnectionStateChanged: (isConnected: boolean) => void = () => {};

  /**
   * Initializes the chat service and connects to the Socket.IO server.
   * @param serverUrl The URL of the Socket.IO server (e.g., 'http://localhost:5001')
   */
  constructor(private serverUrl: string = 'http://localhost:5001') {
    this.socket = io(this.serverUrl);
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

    this.socket.on('disconnect', (reason: string) => {
      console.log('Disconnected from server:', reason);
      this.onConnectionStateChanged(false);
      this.setProcessing(false);
      // Add a local system message
      this.addLocalMessage(
        'You have been disconnected. Please refresh to reconnect.',
        'assistant'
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
        this.setProcessing(false);

        // Find the "typing..." message and replace it with the actual response
        const lastMessage = this.messages[this.messages.length - 1];
        if (lastMessage && lastMessage.isTyping) {
          lastMessage.isTyping = false;
          lastMessage.content = data.message;
          lastMessage.timestamp = new Date();
          // We re-use the ID, so we notify the UI of an update.
          this.onMessageUpdated(lastMessage);
        } else {
          // Fallback: If no typing message was found, just add a new message.
          this.addLocalMessage(data.message, 'assistant');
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
        this.setProcessing(false);

        const errorContent = data.message || 'Sorry, an unknown error occurred.';

        // Find the "typing..." message and replace it with the error
        const lastMessage = this.messages[this.messages.length - 1];
        if (lastMessage && lastMessage.isTyping) {
          lastMessage.isTyping = false;
          lastMessage.content = errorContent;
          lastMessage.timestamp = new Date();
          this.onMessageUpdated(lastMessage);
        } else {
          // Fallback: If no typing message was found, just add a new error message.
          this.addLocalMessage(errorContent, 'assistant');
        }
      }
    );

    /**
     * Handles the 'disconnected' event from the backend (per your Python code).
     */
    this.socket.on('disconnected', (data: { message: string }) => {
      console.log('Server initiated disconnect:', data.message);
      this.addLocalMessage(data.message, 'assistant');
      this.setProcessing(false);
    });
  }

  /**
   * Sets the processing state and notifies listeners.
   */
  private setProcessing(state: boolean): void {
    if (this.isProcessing !== state) {
      this.isProcessing = state;
      this.onProcessingStateChanged(this.isProcessing);
    }
  }

  /**
   * Adds a welcome message if the chat is empty.
   */
  private initializeChat(): void {
    if (this.messages.length === 0) {
      const welcomeMessage: Message = {
        id: this.generateId(),
        content: "Hello! I'm your AI assistant. How can I help you today?",
        role: 'assistant',
        timestamp: new Date(),
      };
      this.messages.push(welcomeMessage);
      // Note: We don't call onMessageAdded here, assuming the UI
      // will call getMessages() on its own initialization.
    }
  }

  /**
   * Adds a message to the chat log locally, without sending to the AI.
   * Fires the onMessageAdded callback.
   * @param content The message content.
   * @param role The role of the sender.
   */
  private addLocalMessage(content: string, role: 'assistant' | 'user'): void {
    const localMessage: Message = {
      id: this.generateId(),
      content,
      role,
      timestamp: new Date(),
    };
    this.messages.push(localMessage);
    this.onMessageAdded(localMessage);
  }

  // --- Public API ---

  /**
   * Get all messages.
   * UI should call this on init to populate the chat.
   */
  getMessages(): Message[] {
    return [...this.messages]; // Return a copy
  }

  /**
   * Adds a user message to the chat, sends it to the server,
   * and adds a "typing" indicator.
   * @param content The text content from the user.
   */
  async addUserMessage(content: string): Promise<ChatResponse> {
    if (!content.trim()) {
      return {
        success: false,
        error: 'Message content cannot be empty',
      };
    }

    if (this.isProcessing) {
      return {
        success: false,
        error: 'Please wait for the previous response to complete.',
      };
    }

    if (!this.socket.connected) {
      return {
        success: false,
        error: 'Not connected to the chat server.',
      };
    }

    this.setProcessing(true);

    // 1. Add the user's message
    const userMessage: Message = {
      id: this.generateId(),
      content: content.trim(),
      role: 'user',
      timestamp: new Date(),
    };
    this.messages.push(userMessage);
    this.onMessageAdded(userMessage);

    // 2. Emit the 'prompt' event to the server.
    // Based on your backend code, we send an object with a 'prompt' key.
    try {
      this.socket.emit('prompt', { prompt: userMessage.content });
    } catch (error) {
      this.setProcessing(false);
      const err = error instanceof Error ? error.message : 'Socket emit error';
      // Add a local error message
      this.addLocalMessage(`Error sending message: ${err}`, 'assistant');
      return { success: false, error: err };
    }

    // 3. Add a "typing" indicator
    const typingMessage: Message = {
      id: this.generateId(),
      content: '...', // Your UI can replace this with a typing animation
      role: 'assistant',
      timestamp: new Date(),
      isTyping: true,
    };
    this.messages.push(typingMessage);
    this.onMessageAdded(typingMessage);

    return {
      message: userMessage,
      success: true,
    };
  }

  /**
   * Clear all messages from the chat.
   */
  clearMessages(): void {
    this.messages = [];
    // Note: You might want a callback here, e.g., onChatCleared()
    // For now, we'll just re-add the welcome message.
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
