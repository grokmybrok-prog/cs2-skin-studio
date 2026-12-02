/** Fetch client for the local backend. Import from the React app; do not add UI here. */

import type { ApiError, ApiKey, Job, Pipeline, Project, ProjectList } from "./types";

export interface ClientOptions {
  baseUrl?: string;
}

export class StudioClient {
  readonly baseUrl: string;

  constructor(options: ClientOptions = {}) {
    this.baseUrl = options.baseUrl ?? "http://127.0.0.1:8765";
  }

  async health(): Promise<Record<string, unknown>> {
    return this.request("GET", "/api/v1/health");
  }

  async listProjects(query: Record<string, string | number | boolean | undefined> = {}): Promise<ProjectList> {
    return this.request("GET", "/api/v1/projects", undefined, query);
  }

  async createProject(body: { name: string; description?: string; tags?: string[]; favorite?: boolean }): Promise<Project> {
    return this.request("POST", "/api/v1/projects", body);
  }

  async getProject(id: string): Promise<Project> {
    return this.request("GET", `/api/v1/projects/${id}`);
  }

  async updateProject(id: string, body: Record<string, unknown>): Promise<Project> {
    return this.request("PATCH", `/api/v1/projects/${id}`, body);
  }

  async verifyProject(id: string, body: { actor: string; note: string; evidence: string }): Promise<Project> {
    return this.request("POST", `/api/v1/projects/${id}/verify`, body);
  }

  async publishProject(id: string, body: { actor: string; note: string; destination: string }): Promise<Project> {
    return this.request("POST", `/api/v1/projects/${id}/publish`, body);
  }

  async listJobs(query: Record<string, string | number | undefined> = {}): Promise<{ items: Job[]; total: number }> {
    return this.request("GET", "/api/v1/jobs", undefined, query);
  }

  async getJob(id: string): Promise<Job> {
    return this.request("GET", `/api/v1/jobs/${id}`);
  }

  async pauseJob(id: string): Promise<Job> {
    return this.request("POST", `/api/v1/jobs/${id}/pause`);
  }

  async resumeJob(id: string): Promise<Job> {
    return this.request("POST", `/api/v1/jobs/${id}/resume`);
  }

  async cancelJob(id: string): Promise<Job> {
    return this.request("POST", `/api/v1/jobs/${id}/cancel`);
  }

  async retryJob(id: string): Promise<Job> {
    return this.request("POST", `/api/v1/jobs/${id}/retry`);
  }

  async enqueue(path: string, body: Record<string, unknown>): Promise<Job> {
    return this.request("POST", path, body);
  }

  async startAutoStudio(body: {
    project_id: string;
    prompt: string;
    use_test_resources: true;
    priority?: "low" | "normal" | "high" | "urgent";
  }): Promise<Pipeline> {
    return this.request("POST", "/api/v1/auto-studio/runs", body);
  }

  async getAutoStudioRun(id: string): Promise<Pipeline> {
    return this.request("GET", `/api/v1/auto-studio/runs/${id}`);
  }

  async listApiKeys(): Promise<ApiKey[]> {
    return this.request("GET", "/api/v1/settings/api-keys");
  }

  async createApiKey(body: { provider: string; label: string; secret: string }): Promise<ApiKey> {
    return this.request("POST", "/api/v1/settings/api-keys", body);
  }

  private async request<T>(
    method: string,
    path: string,
    body?: unknown,
    query?: Record<string, string | number | boolean | undefined>,
  ): Promise<T> {
    const url = new URL(path, this.baseUrl);
    if (query) {
      for (const [key, value] of Object.entries(query)) {
        if (value !== undefined) url.searchParams.set(key, String(value));
      }
    }
    const response = await fetch(url, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (!response.ok) {
      let payload: ApiError | undefined;
      try {
        payload = (await response.json()) as ApiError;
      } catch {
        payload = undefined;
      }
      throw new Error(payload?.message ?? `${method} ${path} failed with ${response.status}`);
    }
    if (response.status === 204) return undefined as T;
    return (await response.json()) as T;
  }
}
