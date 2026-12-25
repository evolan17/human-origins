import type { CommandType, NotificationType } from "./events";
export type Frame = {
  type: NotificationType;
  conversation_id: string | null;
  run_id: string | null;
  sequence: number;
  payload: Record<string, unknown>;
  event_id: string;
  protocol_version: "1.0";
  timestamp: string;
};
export type Status =
  | "连接中"
  | "已连接"
  | "重连中"
  | "登录已过期"
  | "连接数超限"
  | "连接出错";
type Command = {
  type: CommandType;
  request_id?: string;
  conversation_id?: string;
  run_id?: string;
  payload?: { content?: string; after?: number; turn?: number };
};

export class Cursor {
  readonly offsets = new Map<string, number>();
  take({ run_id: id, sequence: n, type }: Frame) {
    if (!id || !n || type === "snapshot.required") return true;
    if ((this.offsets.get(id) || 0) >= n) return false;
    this.offsets.set(id, n);
    return true;
  }
}

export class RealtimeClient {
  private socket?: WebSocket;
  private heartbeat?: ReturnType<typeof setInterval>;
  private retry?: ReturnType<typeof setTimeout>;
  private closed = false;
  private retries = 0;
  private queue: Command[] = [];
  private pending?: Command;
  private cursor = new Cursor();
  private active?: string;
  private last = 0;
  constructor(
    private id: string,
    private status: (s: Status) => void,
    private event: (e: Frame) => void,
  ) {}
  connect() {
    if (this.closed || (this.socket && this.socket.readyState < 2)) return;
    this.status(this.retries ? "重连中" : "连接中");
    const ws = (this.socket = new WebSocket(
      (location.protocol === "https:" ? "wss://" : "ws://") +
        location.host +
        "/api/v1/realtime",
    ));
    ws.onopen = () => {
      this.status("已连接");
      this.retries = 0;
      this.last = Date.now();
      if (this.active)
        this.resume(this.active, this.cursor.offsets.get(this.active) || 0);
      else this.send({ type: "conversation.subscribe" });
      if (this.pending) this.send(this.pending);
      for (const command of this.queue.splice(0)) this.send(command);
      this.heartbeat = setInterval(() => {
        if (Date.now() - this.last > 35000) ws.close();
        else this.send({ type: "ping" });
      }, 15000);
    };
    ws.onerror = () => this.status("连接出错");
    ws.onclose = (e) => {
      clearInterval(this.heartbeat);
      if (this.closed) return;
      if (e.code === 4401 || e.code === 4429) {
        this.status(e.code === 4401 ? "登录已过期" : "连接数超限");
        return;
      }
      this.status("重连中");
      this.retry = setTimeout(
        () => this.connect(),
        Math.min(10000, 400 * 2 ** this.retries++) + Math.random() * 250,
      );
    };
    ws.onmessage = ({ data }) => {
      if (this.closed) return;
      this.last = Date.now();
      const e = JSON.parse(data) as Frame;
      if (
        e.protocol_version !== "1.0" ||
        (e.conversation_id && e.conversation_id !== this.id)
      )
        return;
      if (
        e.type === "error" ||
        (e.type === "message.accepted" &&
          this.pending?.request_id === e.payload.request_id)
      )
        this.pending = undefined;
      if (!this.cursor.take(e)) return;
      if (e.type === "message.accepted" && e.run_id) this.active = e.run_id;
      if (
        ["agent.failed", "agent.completed", "agent.cancelled"].includes(e.type)
      )
        this.active = undefined;
      this.event(e);
    };
  }
  private send(command: Command) {
    if (this.socket?.readyState === WebSocket.OPEN)
      this.socket.send(
        JSON.stringify({
          protocol_version: "1.0",
          conversation_id: this.id,
          ...command,
        }),
      );
    else if (command.type === "agent.cancel" && this.queue.length < 8)
      this.queue.push(command);
  }
  resume(run_id: string, after: number) {
    this.active = run_id;
    this.cursor.offsets.set(run_id, after);
    this.send({ type: "run.resume", run_id, payload: { after } });
  }
  ask(content: string, turn?: number) {
    if (this.pending || this.active || this.closed) return false;
    this.pending = {
      type: "message.send",
      request_id: crypto.randomUUID(),
      payload: { content, turn },
    };
    this.send(this.pending);
    return true;
  }
  cancel() {
    if (this.active)
      this.send({
        type: "agent.cancel",
        run_id: this.active,
        payload: { after: this.cursor.offsets.get(this.active) || 0 },
      });
  }
  settled() {
    this.active = undefined;
  }
  close() {
    this.closed = true;
    clearInterval(this.heartbeat);
    clearTimeout(this.retry);
    this.socket?.close();
  }
}
