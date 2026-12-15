class MockWebSocket {
  static readonly CONNECTING = 0;
  static readonly OPEN = 1;
  static readonly CLOSED = 3;
  static instances: MockWebSocket[] = [];

  readyState = MockWebSocket.CONNECTING;
  url: string;
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: (() => void) | null = null;
  sent: string[] = [];

  constructor(url: string) {
    this.url = url;
    MockWebSocket.instances.push(this);
  }

  send(data: string) {
    this.sent.push(data);
  }

  close() {
    this.readyState = MockWebSocket.CLOSED;
    this.onclose?.();
  }

  open() {
    this.readyState = MockWebSocket.OPEN;
    this.onopen?.();
  }

  emitMessage(data: string) {
    this.onmessage?.({ data });
  }

  emitError() {
    this.onerror?.();
  }
}

type MutableGlobals = {
  WebSocket: unknown;
  window: unknown;
};

const globals = globalThis as unknown as MutableGlobals;

describe("HumanFirstWebSocketClient URL construction", () => {
  beforeEach(() => {
    jest.resetModules();
    process.env.NEXT_PUBLIC_WS_URL = "ws://test-backend:8000";
    globals.window = { location: { protocol: "http:", hostname: "localhost" } };
    globals.WebSocket = MockWebSocket;
    MockWebSocket.instances = [];
  });

  afterEach(() => {
    delete globals.WebSocket;
    delete globals.window;
    jest.useRealTimers();
  });

  it("uses the configured origin and encodes the access token in the query string", async () => {
    const { HumanFirstWebSocketClient } = await import("@/lib/websocket-client");
    const client = new HumanFirstWebSocketClient("/api/v1/ws", "a token/with+symbols");
    const url = (client as unknown as { url: string }).url;
    expect(url).toBe(
      "ws://test-backend:8000/api/v1/ws?token=a%20token%2Fwith%2Bsymbols"
    );
  });

  it("uses & when the path already has a query string", async () => {
    const { HumanFirstWebSocketClient } = await import("@/lib/websocket-client");
    const client = new HumanFirstWebSocketClient("/api/v1/ws?org=demo", "token");
    expect((client as unknown as { url: string }).url).toBe(
      "ws://test-backend:8000/api/v1/ws?org=demo&token=token"
    );
  });

  it("omits the token query parameter when unauthenticated", async () => {
    const { HumanFirstWebSocketClient } = await import("@/lib/websocket-client");
    const client = new HumanFirstWebSocketClient();
    expect((client as unknown as { url: string }).url).toBe(
      "ws://test-backend:8000/api/v1/ws"
    );
  });
});

describe("HumanFirstWebSocketClient lifecycle", () => {
  beforeEach(() => {
    jest.resetModules();
    jest.useFakeTimers();
    process.env.NEXT_PUBLIC_WS_URL = "ws://test-backend:8000";
    globals.window = { location: { protocol: "http:", hostname: "localhost" } };
    globals.WebSocket = MockWebSocket;
    MockWebSocket.instances = [];
  });

  afterEach(() => {
    delete globals.WebSocket;
    delete globals.window;
    jest.useRealTimers();
  });

  it("reports connection status and delivers parsed messages", async () => {
    const { HumanFirstWebSocketClient } = await import("@/lib/websocket-client");
    const client = new HumanFirstWebSocketClient("/api/v1/ws", "token");
    const statuses: string[] = [];
    const messages: Array<{ type: string; payload: unknown }> = [];

    client.onStatusChange((status) => statuses.push(status));
    const offMessage = client.onMessage<{ value: number }>((message) => {
      messages.push(message as unknown as { type: string; payload: unknown });
    });

    client.connect();
    const socket = MockWebSocket.instances[0];
    expect(statuses).toEqual(["disconnected", "connecting"]);

    socket.open();
    expect(statuses).toEqual(["disconnected", "connecting", "connected"]);

    socket.emitMessage(JSON.stringify({ type: "tick", payload: { value: 7 }, timestamp: "now" }));
    socket.emitMessage("not json");
    expect(messages).toHaveLength(1);
    expect(messages[0]).toMatchObject({ type: "tick", payload: { value: 7 }, timestamp: "now" });

    offMessage();
    socket.emitMessage(JSON.stringify({ type: "ignored", payload: {}, timestamp: "now" }));
    expect(messages).toHaveLength(1);
  });

  it("sends only while the socket is open and ignores duplicate connect calls", async () => {
    const { HumanFirstWebSocketClient } = await import("@/lib/websocket-client");
    const client = new HumanFirstWebSocketClient("/api/v1/ws", "token");

    client.send("before", { n: 1 });
    client.connect();
    const socket = MockWebSocket.instances[0];
    socket.open();

    client.connect();
    expect(MockWebSocket.instances).toHaveLength(1);

    client.send("tick", { n: 2 });
    expect(socket.sent).toHaveLength(1);
    expect(JSON.parse(socket.sent[0])).toMatchObject({ type: "tick", payload: { n: 2 } });
    expect(JSON.parse(socket.sent[0]).timestamp).toEqual(expect.any(String));
  });

  it("reconnects on an unexpected close and stops after an explicit disconnect", async () => {
    const { HumanFirstWebSocketClient } = await import("@/lib/websocket-client");
    const client = new HumanFirstWebSocketClient("/api/v1/ws", "token");
    const statuses: string[] = [];
    client.onStatusChange((status) => statuses.push(status));

    client.connect();
    const first = MockWebSocket.instances[0];
    first.open();
    first.close();

    expect(statuses).toContain("disconnected");
    jest.advanceTimersByTime(1000);
    expect(MockWebSocket.instances).toHaveLength(2);

    client.disconnect();
    const countAfterDisconnect = MockWebSocket.instances.length;
    jest.advanceTimersByTime(30000);
    expect(MockWebSocket.instances).toHaveLength(countAfterDisconnect);
    expect(statuses[statuses.length - 1]).toBe("disconnected");
  });

  it("reports socket errors and unsubscribes from status listeners", async () => {
    const { HumanFirstWebSocketClient } = await import("@/lib/websocket-client");
    const client = new HumanFirstWebSocketClient("/api/v1/ws", "token");
    const statuses: string[] = [];

    const offStatus = client.onStatusChange((status) => statuses.push(status));
    client.connect();
    MockWebSocket.instances[0].emitError();
    expect(statuses[statuses.length - 1]).toBe("error");

    offStatus();
    client.disconnect();
    expect(statuses[statuses.length - 1]).toBe("error");
  });
});
