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
  attachmentName?: string | null; // <-- For single attachment name display
  attachmentNames?: string[] | null; // <-- ADDED: For multiple attachment names
}

/**
 * ChatSession - Represents a session from the history list
 */
export interface ChatSession {
  _id: string;
  created_at: string; // ISO string
  thumbnail?: string;
}

/**
 * ServerHistoryMessageItem - Represents the actual shape of historical messages
 * as implied by your loadSessionMessages function.
 */
interface ServerHistoryMessageItem {
  message_id: string;
  question: string; // User's prompt
  response: string; // Assistant's reply
  evaluation: number;
  attachment?: string | null; // The user's attachment filename
  attachments?: string[] | null; // <-- ADDED: For multiple attachments in history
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
  public onSessionCreated: (session: ChatSession) => void = () => {};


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

  // --- (initializeSocketListeners and other methods remain the same) ---
  // ... (connect, initializeSocketListeners, 'result', 'progress', 'error' handlers)

  private initializeSocketListeners(): void {
    this.socket.on('connect', () => {
      this.socketId = this.socket.id;

      if (!this.isReadOnly) {
        this.activeSessionId = this.socket.id;
        this.onActiveSessionChanged(this.activeSessionId);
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
          'Foste desconectado. Por favor, actualiza a página para voltar a ligar.',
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
        thumbnail?: string;
      }) => {
        console.log('Received result:', data);

        if (this.activeSessionId !== data.conversationId && data.thumbnail) {
          console.log('New session detected with thumbnail:', data.thumbnail);
          this.onSessionCreated({
            _id: data.conversationId,
            created_at: new Date().toISOString(),
            thumbnail: data.thumbnail,
          });
        }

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
        thumbnail?: string;
      }) => {
        console.error('Received error:', data);

        if (this.activeSessionId !== data.conversationId && data.thumbnail) {
          this.onSessionCreated({
            _id: data.conversationId,
            created_at: new Date().toISOString(),
            thumbnail: data.thumbnail,
          });
        }

        this.activeSessionId = data.conversationId;
        this.onActiveSessionChanged(this.activeSessionId);
        this.stopProcessing();

        const errorContent = data.message || 'Desculpa, ocorreu um erro desconhecido.';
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
      content: 'A contactar o assistente…',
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
          'Desculpa, o pedido excedeu o tempo limite. Por favor, tenta novamente.';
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
        "Olá! Sou o teu assistente de IA. Como posso ajudar-te hoje?",
        'assistant'
      );
    }
  }

  // --- MODIFIED: To handle multiple attachment names ---
  private addLocalMessage(
    content: string,
    role: 'assistant' | 'user',
    isSystem = false,
    serverId?: string,
    context: string | null = null,
    attachmentNames: string[] | null = null // <-- Changed to array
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
      attachmentNames: attachmentNames, // <-- Changed to array
      attachmentName: attachmentNames?.[0] || null // Keep first for backward compatibility if needed
    };
    this.messages.push(localMessage);
    this.onMessageAdded(localMessage);
    return localMessage;
  }
  // --- END MODIFICATION ---

  // --- Public API ---

  getMessages(): Message[] {
    return [...this.messages];
  }

  getActiveSessionId(): string | null {
    return this.activeSessionId;
  }

  // --- NEW HELPER: Convert File to Base64 ---
  private fileToBase64(file: File): Promise<string> {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.readAsDataURL(file);
      reader.onload = () => resolve(reader.result as string);
      reader.onerror = error => reject(error);
    });
  }

  // --- MODIFIED: To handle a LIST of attachments ---
  public async addUserMessage(content: string, attachmentFiles: File[] | null = null): Promise<ChatResponse> {

    const hasFiles = attachmentFiles && attachmentFiles.length > 0;

    // Modified check: must have content OR files
    if (!content.trim() && !hasFiles) {
      return { success: false, error: 'Message or attachment cannot be empty' };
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

    // Add local message with attachment names for display
    const userMessage = this.addLocalMessage(
      content.trim(),
      'user',
      false,
      undefined,
      null,
      attachmentFiles?.map(f => f.name) || null // Pass list of filenames
    );

    this.startProcessing();

    // --- FIX: Changed 'try:' to 'try {' ---
    try {
      let attachmentsPayload: any[] = []; // Send an empty list by default
      if (hasFiles && attachmentFiles) {
        // Use Promise.all to convert all files in parallel
        attachmentsPayload = await Promise.all(
          attachmentFiles.map(async (file) => {
            const base64Data = await this.fileToBase64(file);
            return {
              data: base64Data,
              filename: file.name,
              content_type: file.type,
            };
          })
        );
      }

      // Logic to determine if sessionId should be sent
      let sessionIdToSend: string | null = null;
      if (this.isReadOnly || this.activeSessionId !== this.socketId) {
         sessionIdToSend = this.activeSessionId;
      }

      const promptData = {
        prompt: userMessage.content,
        sessionId: sessionIdToSend,
        attachments: attachmentsPayload, // <-- Changed from 'attachment' to 'attachments'
      };

      console.log('Emitting prompt event:', {
        prompt: promptData.prompt,
        sessionId: promptData.sessionId,
        attachments: `${attachmentsPayload.length} file(s)`
      });

      this.socket.emit('prompt', promptData);

    } catch (error) {
      this.stopProcessing();
      const err = error instanceof Error ? error.message : 'Socket emit error';
      this.addLocalMessage(`Error sending message: ${err}`, 'assistant', true);
      return { success: false, error: err };
    }
    // --- END FIX ---

    return { message: userMessage, success: true };
  }
  // --- END MODIFICATION ---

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
        throw new Error(`Server responded with ${response.status}`);
      }
      const data: EvaluationStats = await response.json();
      return data;
    } catch (error) {
      console.error('Failed to fetch evaluation stats:', error);
      return { count: 0, median: null };
    }
  }

  // --- NEW SESSION METHODS ---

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

  // --- MODIFIED: To handle attachments in history ---
  public async loadSessionMessages(sessionId: string): Promise<void> {
    try {
      const response = await fetch(`${this.serverUrl}/sessions/${sessionId}/messages`, {
        method: 'GET'
      });
      if (!response.ok) {
        throw new Error(`Server responded with ${response.status}`);
      }

      const historyItems: ServerHistoryMessageItem[] = await response.json();

      this.messages = [];
      this.onChatCleared();

      this.messages = historyItems.flatMap((item, index) => {
        const baseTimestamp = new Date();
        const [assistantContent, assistantContext] = this.parseMessageAndContext(item.response);

        // --- MODIFICATION: Handle both single 'attachment' and list 'attachments' ---
        let attachmentNames: string[] | null = null;
        if (item.attachments) {
            attachmentNames = item.attachments; // Use new list field
        } else if (item.attachment) {
            attachmentNames = [item.attachment]; // Fallback to old single field
        }
        // --- END MODIFICATION ---

        const userMessage: Message = {
          id: this.generateId(),
          serverId: item.message_id,
          content: item.question,
          context: null,
          role: 'user',
          timestamp: new Date(baseTimestamp.getTime() + index * 2000),
          isTyping: false,
          rating: item.evaluation > 0 ? item.evaluation : null,
          attachmentNames: attachmentNames, // <-- Use new list
          attachmentName: attachmentNames?.[0] || null
        };

        const assistantMessage: Message = {
          id: this.generateId(),
          serverId: item.message_id,
          content: assistantContent,
          context: assistantContext,
          role: 'assistant',
          timestamp: new Date(baseTimestamp.getTime() + index * 2000 + 1000),
          isTyping: false,
          rating: item.evaluation > 0 ? item.evaluation : null
        };

        return [userMessage, assistantMessage];
      });

      this.messages.forEach(msg => this.onMessageAdded(msg));

      this.isReadOnly = true;
      this.onReadOnlyStateChanged(true);

      this.activeSessionId = sessionId;
      this.onActiveSessionChanged(this.activeSessionId);
      this.stopProcessing();

    } catch (error) {
      console.error(`Failed to load messages for session ${sessionId}:`, error);
    }
  }

  public startNewSession(): void {
    this.isReadOnly = false;
    this.onReadOnlyStateChanged(false);
    this.activeSessionId = null;
    this.onActiveSessionChanged(null);

    this.messages = [];
    this.onChatCleared();

    this.stopProcessing();

    this.socket.disconnect();
    this.socket.connect();
  }

  // --- END NEW SESSION METHODS ---


  clearMessages(): void {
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
