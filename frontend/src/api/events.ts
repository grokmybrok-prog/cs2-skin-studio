/** WebSocket events. See docs/WEBSOCKET.md. */

export type ProgressEventType = "hello" | "job.progress" | "job.status" | "pipeline.updated";

export interface ProgressEvent {
  type: ProgressEventType | string;
  schema_version: number;
  ts: string;
  job_id?: string | null;
  project_id?: string | null;
  pipeline_id?: string | null;
  status?: string | null;
  progress?: number | null;
  message?: string | null;
  implementation?: "stub" | "platform" | string | null;
}

export interface ProgressSocketOptions {
  baseUrl?: string;
  jobId?: string;
  projectId?: string;
  onEvent: (event: ProgressEvent) => void;
}

export function progressUrl(options: Omit<ProgressSocketOptions, "onEvent"> = {}): string {
  const httpBase = options.baseUrl ?? "http://127.0.0.1:8765";
  const url = new URL("/api/v1/ws/progress", httpBase);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  if (options.jobId) url.searchParams.set("job_id", options.jobId);
  if (options.projectId) url.searchParams.set("project_id", options.projectId);
  return url.toString();
}

export function connectProgress(options: ProgressSocketOptions): WebSocket {
  const socket = new WebSocket(progressUrl(options));
  socket.addEventListener("message", (message) => {
    options.onEvent(JSON.parse(String(message.data)) as ProgressEvent);
  });
  return socket;
}
