import { afterEach, expect, it, vi } from "vitest";
import { Cursor, Frame, RealtimeClient } from "./client";
function frame(sequence: number, type: Frame["type"] = "message.block"): Frame {
  return {
    type,
    run_id: "run",
    conversation_id: "chat",
    event_id: String(sequence),
    timestamp: new Date().toISOString(),
    protocol_version: "1.0",
    payload: {},
    sequence,
  };
}
it("drops duplicate and late events per run, accepts a snapshot notice", () => {
  const c = new Cursor();
  expect(c.take(frame(2))).toBe(true);
  expect(c.take(frame(1))).toBe(false);
  expect(c.take(frame(2))).toBe(false);
  expect(c.take(frame(2, "snapshot.required"))).toBe(true);
  expect(c.take({ ...frame(1), run_id: "new" })).toBe(true);
});
class Socket {
  static OPEN = 1;
  static all: Socket[] = [];
  readyState = 1;
  sent: string[] = [];
  onopen = () => {};
  onclose = (_e: { code: number }) => {};
  onmessage = (_e: { data: string }) => {};
  constructor() {
    Socket.all.push(this);
  }
  send(s: string) {
    this.sent.push(s);
  }
  close() {
    this.readyState = 3;
    this.onclose({ code: 1006 });
  }
}
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  Socket.all = [];
});
it("reuses request id before ack and resumes by sequence after ack", () => {
  vi.useFakeTimers();
  vi.stubGlobal("WebSocket", Socket);
  vi.stubGlobal("location", { host: "localhost:8080", protocol: "http:" });
  const rt = new RealtimeClient("chat", vi.fn(), vi.fn());
  rt.connect();
  const ws = Socket.all[0];
  ws.onopen();
  expect(rt.ask("question")).toBe(true);
  expect(rt.ask("duplicate")).toBe(false);
  const command = JSON.parse(ws.sent[1]);
  ws.close();
  vi.advanceTimersByTime(1500);
  const second = Socket.all[1];
  second.onopen();
  expect(JSON.parse(second.sent[1])).toEqual(command);
  second.onmessage({
    data: JSON.stringify({
      ...frame(1, "message.accepted"),
      payload: { request_id: command.request_id },
    }),
  });
  second.onmessage({ data: JSON.stringify(frame(2)) });
  second.close();
  vi.advanceTimersByTime(1500);
  const third = Socket.all[2];
  third.onopen();
  expect(third.sent).toHaveLength(1);
  expect(JSON.parse(third.sent[0])).toMatchObject({
    type: "run.resume",
    payload: { after: 2 },
  });
  rt.close();
});
