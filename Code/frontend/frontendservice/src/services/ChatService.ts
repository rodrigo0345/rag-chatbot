import { io, Socket } from 'socket.io-client';

/**
 * Message - Represents a single chat message
 */
export interface Message {
  id: string; // Client-side unique ID
  serverId?: string; // Server-side unique ID (message_id)
  content: string;
  context?: string | null; // For collapsible sources/context
  role: 'user' | 'assistant';
  timestamp: Date;
  isTyping?: boolean;
  rating?: number | null; // UI state for rating (evaluation)
}

/**
 * ChatSession - Represents a session from the history list
 */
export interface ChatSession {
  _id: string;
  created_at: string; // ISO string
  thumbnail?: string; // <-- ADDED: For session summary
}

/**
 * ServerHistoryItem - Represents the shape of the historical data
 * based on the JSON provided.
 */
interface ServerHistoryItem {
  agent: string;
  evaluation: number;
  message_id: string;
  prompt: string;
  question: string;
  response: string;
}

/**
 * EvaluationStats - Represents the stats from the /stats endpoint
 */
export interface EvaluationStats {
  count: number;
  median: number | null;
}

/**
 * Chat Service - Manages chat operations
 */
export class ChatService {
  private messages: Message[] = [];
  private socket: Socket;
  private isProcessing = false;

  // --- NEW SESSION STATE ---
  private socketId: string | null = null;
  private activeSessionId: string | null = null; // The ID of the session being viewed
  private isReadOnly = false; // True if viewing an old session
  // --- END NEW SESSION STATE ---

  private currentTypingMessage: Message | null = null;
  private processingTimeout: any = null;

  // --- Public Callbacks for UI ---
  public onMessageAdded: (message: Message) => void = () => {};
  public onMessageUpdated: (message: Message) => void = () => {};
  public onProcessingStateChanged: (isProcessing: boolean) => void = () => {};
  public onConnectionStateChanged: (isConnected: boolean) => void = () => {};
  public onChatCleared: () => void = () => {};
  // --- NEW CALLBACKS ---
  public onReadOnlyStateChanged: (isReadOnly: boolean) => void = () => {};
  public onActiveSessionChanged: (sessionId: string | null) => void = () => {};
  public onSessionCreated: (session: ChatSession) => void = () => {}; // <-- ADDED


  constructor(private serverUrl: string = 'http://localhost:5001') {
    this.socket = io(this.serverUrl, {
      transports: ['websocket', 'polling'],
      autoConnect: false, // Don't connect immediately
    });
    this.initializeSocketListeners();
    this.connect(); // Manually connect
  }

  /**
   * Manually connects the socket.
   */
  public connect(): void {
    if (this.socket.connected) return;
    this.socket.connect();
  }

  private initializeSocketListeners(): void {
    this.socket.on('connect', () => {
      this.socketId = this.socket.id;

      // If we are not in read-only mode, the new socket ID is our active session
      if (!this.isReadOnly) {
        this.activeSessionId = this.socket.id;
        this.onActiveSessionChanged(this.activeSessionId);
        // Load the initial welcome message for new sessions
        this.initializeChat();
      }

      console.log('Connected to server with ID:', this.socketId);
      this.onConnectionStateChanged(true);
    });

    this.socket.on('connect_error', (error: any) => {
      console.error('Socket connection error:', error);
    });

    this.socket.on('disconnect', (reason: string) => {
      console.log('Disconnected from server:', reason);
      this.onConnectionStateChanged(false);
      this.stopProcessing();
      if (!this.isReadOnly) {
        this.addLocalMessage(
          'You have been disconnected. Please refresh to reconnect.',
          'assistant',
          true
        );
      }
    });

    this.socket.on(
      'result',
      (data: {
        message: string;
        conversationId: string;
        messageId: string;
        thumbnail?: string; // <-- ADDED
      }) => {
        console.log('Received result:', data);

        // --- FIXED LOGIC: Detect new session by comparing server ID with client's active ID ---
        if (this.activeSessionId !== data.conversationId && data.thumbnail) {
          // This is a new session, inform the UI.
          console.log('New session detected with thumbnail:', data.thumbnail);
          this.onSessionCreated({
            _id: data.conversationId,
            created_at: new Date().toISOString(), // Use current time as it's new
            thumbnail: data.thumbnail,
          });
        }
        // --- END FIXED LOGIC ---

        this.activeSessionId = data.conversationId;
        this.onActiveSessionChanged(this.activeSessionId);
        this.stopProcessing();

        const [content, context] = this.parseMessageAndContext(data.message);

        if (this.currentTypingMessage) {
          this.currentTypingMessage.isTyping = false;
          this.currentTypingMessage.content = content;
          this.currentTypingMessage.context = context;
          this.currentTypingMessage.timestamp = new Date();
          this.currentTypingMessage.serverId = data.messageId;
          this.onMessageUpdated(this.currentTypingMessage);
          this.currentTypingMessage = null;
        } else {
          this.addLocalMessage(content, 'assistant', false, data.messageId, context);
        }
      }
    );

    this.socket.on(
      'progress',
      (data: { message: string; stage: string; messageId: string }) => {
        console.log('Received progress:', data);
        if (this.currentTypingMessage) {
          this.currentTypingMessage.content = data.message;
          this.onMessageUpdated(this.currentTypingMessage);
        }
      }
    );

    this.socket.on(
      'error',
      (data: {
        message: string;
        conversationId: string;
        messageId: string;
        thumbnail?: string; // <-- ADDED
      }) => {
        console.error('Received error:', data);

        // --- NEW LOGIC: Handle new session thumbnail on error (This logic was correct) ---
        if (this.activeSessionId !== data.conversationId && data.thumbnail) {
          // This is a new session, inform the UI.
          this.onSessionCreated({
            _id: data.conversationId,
            created_at: new Date().toISOString(), // Use current time as it's new
            thumbnail: data.thumbnail,
          });
        }
        // --- END NEW LOGIC ---

        this.activeSessionId = data.conversationId;
        this.onActiveSessionChanged(this.activeSessionId);
        this.stopProcessing();

        const errorContent = data.message || 'Sorry, an unknown error occurred.';
        const [content, context] = this.parseMessageAndContext(errorContent);

        if (this.currentTypingMessage) {
          this.currentTypingMessage.isTyping = false;
          this.currentTypingMessage.content = content;
          this.currentTypingMessage.context = context;
          this.currentTypingMessage.timestamp = new Date();
          this.currentTypingMessage.serverId = data.messageId;
          this.onMessageUpdated(this.currentTypingMessage);
          this.currentTypingMessage = null;
        } else {
          this.addLocalMessage(content, 'assistant', false, data.messageId, context);
        }
      }
    );
  }

  private parseMessageAndContext(fullMessage: string): [string, string | null] {
    const regex = /(.*?)(?:\n\n(?:Sources|Context):)(.*)/is;
    const match = fullMessage.match(regex);
    if (match) {
      return [match[1].trim(), match[2].trim()];
    }
    return [fullMessage, null];
  }

  private startProcessing(): void {
    if (this.isProcessing) return;
    this.isProcessing = true;
    this.onProcessingStateChanged(true);

    this.currentTypingMessage = {
      id: this.generateId(),
      content: 'Contacting assistant...',
      context: null,
      role: 'assistant',
      timestamp: new Date(),
      isTyping: true,
      rating: null,
    };
    this.messages.push(this.currentTypingMessage);
    this.onMessageAdded(this.currentTypingMessage);

    clearTimeout(this.processingTimeout);
    this.processingTimeout = setTimeout(() => {
      console.warn('Chat request timed out after 60 seconds.');
      if (!this.isProcessing) return;
      this.stopProcessing();
      if (this.currentTypingMessage) {
        this.currentTypingMessage.isTyping = false;
        this.currentTypingMessage.content =
          'Sorry, the request timed out. Please try again.';
        this.currentTypingMessage.context = null;
        this.currentTypingMessage.timestamp = new Date();
        this.onMessageUpdated(this.currentTypingMessage);
        this.currentTypingMessage = null;
      }
    }, 60000);
  }

  private stopProcessing(): void {
    clearTimeout(this.processingTimeout);
    this.processingTimeout = null;
    if (!this.isProcessing) return;
    this.isProcessing = false;
    this.onProcessingStateChanged(false);
  }

  private initializeChat(): void {
    if (this.messages.length === 0) {
      this.addLocalMessage(
        "Hello! I'm your AI assistant. How can I help you today?",
        'assistant'
      );
    }
  }

  private addLocalMessage(
    content: string,
    role: 'assistant' | 'user',
    isSystem = false,
    serverId?: string,
    context: string | null = null
  ): Message {
    const localMessage: Message = {
      id: this.generateId(),
      serverId: serverId,
      content,
      context: context,
      role,
      timestamp: new Date(),
      isTyping: isSystem,
      rating: null,
    };
    this.messages.push(localMessage);
    this.onMessageAdded(localMessage);
    return localMessage;
  }

  // --- Public API ---

  getMessages(): Message[] {
    return [...this.messages];
  }

  getActiveSessionId(): string | null {
    return this.activeSessionId;
  }

  addUserMessage(content: string): ChatResponse {
    // --- MODIFICATION: Removed isReadOnly check ---
    // if (this.isReadOnly) {
    //   return { success: false, error: 'Cannot send messages in a read-only session.' };
    // }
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

    const userMessage = this.addLocalMessage(content.trim(), 'user');
    this.startProcessing();

    try {
      // --- MODIFICATION: Send activeSessionId with the prompt ---
      console.log('Emitting prompt event:', { prompt: userMessage.content, sessionId: this.activeSessionId });
      this.socket.emit('prompt', {
        prompt: userMessage.content,
        sessionId: this.activeSessionId // Send the active session ID
      });
    } catch (error) {
      this.stopProcessing();
      const err = error instanceof Error ? error.message : 'Socket emit error';
      this.addLocalMessage(`Error sending message: ${err}`, 'assistant', true);
      return { success: false, error: err };
    }

    return { message: userMessage, success: true };
  }

  public async rateMessage(
    messageId: string, // local client-side ID
    serverId: string, // server-side message ID
    rating: number
  ): Promise<void> {
    const message = this.messages.find((m) => m.id === messageId);
    if (!message) {
      console.error('Cannot rate message: local message not found.');
      return;
    }
    if (!this.activeSessionId) {
      console.error('Cannot rate message: no active session ID.');
      return;
    }

    const oldRating = message.rating;
    const newRating = message.rating === rating ? null : rating;
    message.rating = newRating;
    this.onMessageUpdated(message);

    try {
      const response = await fetch(
        `${this.serverUrl}/rate_message`,
        {
          method: 'PUT',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            message_id: serverId,
            evaluation: newRating,
            // --- FIX: Use the activeSessionId ---
            session_id: this.activeSessionId
          }),
        }
      );
      if (!response.ok) {
        throw new Error(`Server responded with ${response.status}`);
      }
      console.log(`Rating for ${serverId} successfully updated to ${newRating}`);
    } catch (error) {
      console.error('Failed to submit rating:', error);
      message.rating = oldRating;
      this.onMessageUpdated(message);
    }
  }

  public async getEvaluationStats(): Promise<EvaluationStats> {
    try {
      const response = await fetch(`${this.serverUrl}/stats`, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
        }
      });
      if (!response.ok) {
        throw new Error(`Server responded.g with ${response.status}`);
      }
      const data: EvaluationStats = await response.json();
      return data;
    } catch (error) {
      console.error('Failed to fetch evaluation stats:', error);
      return { count: 0, median: null };
    }
  }

  // --- NEW SESSION METHODS ---

  /**
   * Fetches all sessions from the server.
   */
  public async getAllSessions(): Promise<ChatSession[]> {
    try {
      const response = await fetch(`${this.serverUrl}/sessions`, {
        method: 'GET'
      });
      if (!response.ok) {
        throw new Error(`Server responded with ${response.status}`);
      }
      const sessions: ChatSession[] = await response.json();
      return sessions.sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
    } catch (error) {
      console.error('Failed to fetch sessions:', error);
      return [];
    }
  }

  /**
   * Loads messages for a specific session and enters read-only mode.
   */
  public async loadSessionMessages(sessionId: string): Promise<void> {
    try {
      const response = await fetch(`${this.serverUrl}/sessions/${sessionId}/messages`, {
        method: 'GET'
      });
      if (!response.ok) {
        throw new Error(`Server responded with ${response.status}`);
      }

      // 1. Get the array of history items from the server
      const historyItems: ServerHistoryItem[] = await response.json();

      // Clear existing chat
      this.messages = [];
      this.onChatCleared();

      // 2. Use flatMap to turn each item into two messages (user + assistant)
      this.messages = historyItems.flatMap((item, index) => {
        const baseTimestamp = new Date(); // No timestamp from server, using current time
        const [assistantContent, assistantContext] = this.parseMessageAndContext(item.response);

        const userMessage: Message = {
          id: this.generateId(),
          serverId: item.message_id,
          content: item.question,
          context: null,
          role: 'user',
          timestamp: new Date(baseTimestamp.getTime() + index * 2000), // Fabricate timestamp
          isTyping: false,
          rating: item.evaluation > 0 ? item.evaluation : null
        };

        const assistantMessage: Message = {
          id: this.generateId(),
          serverId: item.message_id,
          content: assistantContent,
          context: assistantContext,
          role: 'assistant',
          timestamp: new Date(baseTimestamp.getTime() + index * 2000 + 1000), // Fabricate timestamp
          isTyping: false,
          rating: item.evaluation > 0 ? item.evaluation : null
        };

        return [userMessage, assistantMessage];
      });

      // Update UI
      this.messages.forEach(msg => this.onMessageAdded(msg));

      // --- MODIFICATION: We still set this to true so the 'connect' handler
      // doesn't overwrite our activeSessionId if the socket reconnects.
      // The UI (Vue file) will be changed to ignore this flag for disabling input.
      this.isReadOnly = true;
      this.onReadOnlyStateChanged(true);
      // --- END MODIFICATION ---

      this.activeSessionId = sessionId;
      this.onActiveSessionChanged(this.activeSessionId);
      this.stopProcessing(); // Stop any active processing

    } catch (error) {
      console.error(`Failed to load messages for session ${sessionId}:`, error);
    }
  }

  /**
   * Creates a new session.
   * In this architecture, this means disconnecting and reconnecting the socket
   * to get a new session ID from the backend.
   */
  public startNewSession(): void {
    // 1. Set state to non-read-only
    this.isReadOnly = false;
    this.onReadOnlyStateChanged(false);
    this.activeSessionId = null; // Will be set on connect
    this.onActiveSessionChanged(null);

    // 2. Clear local messages
    this.messages = [];
    this.onChatCleared();

    // 3. Stop any processing
    this.stopProcessing();

    // 4. Disconnect and reconnect the socket
    // This will trigger the 'connect' event, which will
    // create the new session ID and call initializeChat().
    this.socket.disconnect();
    this.socket.connect();
  }

  // --- END NEW SESSION METHODS ---


  clearMessages(): void {
    // This is now an alias for starting a new session
    this.startNewSession();
  }

  getMessageCount(): number {
    return this.messages.length;
  }

  isCurrentlyProcessing(): boolean {
    return this.isProcessing;
  }

  disconnect(): void {
    this.socket.disconnect();
  }

  private generateId(): string {
    return `msg_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
  }
}

// Helper type, not exported
interface ChatResponse {
  message?: Message;
  success: boolean;
  error?: string;
}
