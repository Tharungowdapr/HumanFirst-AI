export type WebSocketStatus = "connecting" | "connected" | "disconnected" | "error";

export interface WebSocketMessage<T = unknown> {
  type: string;
  payload: T;
  timestamp: string;
}

type MessageListener<T = unknown> = (msg: WebSocketMessage<T>) => void;
type StatusListener = (status: WebSocketStatus) => void;

export class HumanFirstWebSocketClient {
  private url: string;
  private socket: WebSocket | null = null;
  private messageListeners = new Set<MessageListener>();
  private statusListeners = new Set<StatusListener>();
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private manualClose = false;
  private status: WebSocketStatus = "disconnected";

  constructor(path = "/api/v1/ws", token?: string | null) {
    const base =
      process.env.NEXT_PUBLIC_WS_URL ||
      (typeof window !== "undefined"
        ? `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.hostname}:8000`
        : "ws://localhost:8000");
    const separator = path.includes("?") ? "&" : "?";
    this.url = `${base}${path}${token ? `${separator}token=${encodeURIComponent(token)}` : ""}`;
  }

  connect(): void {
    if (typeof window === "undefined") return;
    if (this.socket && this.socket.readyState === WebSocket.OPEN) return;

    this.manualClose = false;
    this.setStatus("connecting");

    try {
      this.socket = new WebSocket(this.url);
      this.socket.onopen = () => {
        this.reconnectAttempts = 0;
        this.setStatus("connected");
      };

      this.socket.onmessage = (event) => {
        try {
          const parsed = JSON.parse(String(event.data)) as WebSocketMessage;
          this.messageListeners.forEach((cb) => cb(parsed));
        } catch {
          // ignore malformed messages
        }
      };

      this.socket.onerror = () => {
        this.setStatus("error");
      };

      this.socket.onclose = () => {
        this.setStatus("disconnected");
        if (!this.manualClose && this.reconnectAttempts < this.maxReconnectAttempts) {
          const delay = Math.min(1000 * 2 ** this.reconnectAttempts, 15000);
          this.reconnectAttempts += 1;
          this.reconnectTimer = setTimeout(() => this.connect(), delay);
        }
      };
    } catch {
      this.setStatus("error");
    }
  }

  disconnect(): void {
    this.manualClose = true;
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.socket) {
      this.socket.close();
      this.socket = null;
    }
    this.setStatus("disconnected");
  }

  send(type: string, payload: unknown): void {
    if (this.socket?.readyState === WebSocket.OPEN) {
      this.socket.send(
        JSON.stringify({
          type,
          payload,
          timestamp: new Date().toISOString(),
        })
      );
    }
  }

  onMessage<T = unknown>(listener: MessageListener<T>): () => void {
    const wrapped = listener as MessageListener;
    this.messageListeners.add(wrapped);
    return () => {
      this.messageListeners.delete(wrapped);
    };
  }

  onStatusChange(listener: StatusListener): () => void {
    this.statusListeners.add(listener);
    listener(this.status);
    return () => {
      this.statusListeners.delete(listener);
    };
  }

  private setStatus(next: WebSocketStatus): void {
    this.status = next;
    this.statusListeners.forEach((cb) => cb(next));
  }
}
