"use client";

import { createContext, useContext, useEffect, useMemo, useRef, useState } from "react";
import { getAccessToken } from "@/lib/auth";
import { HumanFirstWebSocketClient } from "@/lib/websocket-client";
import { useAuth } from "@/features/authentication/auth-provider";

export interface LiveEvent {
  event_id: string;
  event_type: string;
  timestamp: string;
  source: string;
  organization_id: string;
  payload: Record<string, unknown>;
}

type ConnectionStatus = "connecting" | "connected" | "disconnected" | "error";

interface LiveEventContextValue {
  status: ConnectionStatus;
  events: LiveEvent[];
  lastEvent: LiveEvent | null;
  eventCount: number;
  clearEvents: () => void;
}

const LiveEventContext = createContext<LiveEventContextValue | null>(null);

export function LiveEventProvider({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const [status, setStatus] = useState<ConnectionStatus>("disconnected");
  const [events, setEvents] = useState<LiveEvent[]>([]);
  const clientRef = useRef<HumanFirstWebSocketClient | null>(null);

  useEffect(() => {
    const token = getAccessToken();
    if (!token || !user) return;
    const client = new HumanFirstWebSocketClient("/api/v1/ws", token);
    clientRef.current = client;
    const offStatus = client.onStatusChange((s) => setStatus(s));
    const offMessage = client.onMessage<LiveEvent>((message) => {
      const envelope = message as unknown as LiveEvent;
      if (!envelope.event_type || envelope.event_type === "heartbeat") return;
      setEvents((current) => [envelope, ...current].slice(0, 100));
    });
    client.connect();
    return () => {
      offStatus();
      offMessage();
      client.disconnect();
      clientRef.current = null;
    };
  }, [user]);

  const value = useMemo<LiveEventContextValue>(
    () => ({
      status,
      events,
      lastEvent: events[0] ?? null,
      eventCount: events.length,
      clearEvents: () => setEvents([]),
    }),
    [status, events]
  );

  return <LiveEventContext.Provider value={value}>{children}</LiveEventContext.Provider>;
}

export function useLiveEvents(): LiveEventContextValue {
  const ctx = useContext(LiveEventContext);
  if (!ctx) throw new Error("useLiveEvents must be used inside LiveEventProvider");
  return ctx;
}
