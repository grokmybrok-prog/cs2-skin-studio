/** Types for the CS2 Skin Studio backend. Stub results are test resources, not CS2 skins. */

/** Section 24 statuses, in order. `archived` is a flag, not a status. */
export type ProjectStatus =
  | "idea"
  | "concept"
  | "textures"
  | "editing"
  | "testing"
  | "ready_for_cs2"
  | "verified"
  | "published";

export const PROJECT_STATUS_LABELS_RU: Record<ProjectStatus, string> = {
  idea: "Идея",
  concept: "Концепт",
  textures: "Создание текстур",
  editing: "Редактирование",
  testing: "Тестирование",
  ready_for_cs2: "Готов к проверке в CS2",
  verified: "Проверен",
  published: "Опубликован",
};

export type PriorityName = "low" | "normal" | "high" | "urgent";

export type JobStatus =
  | "queued"
  | "running"
  | "paused"
  | "succeeded"
  | "failed"
  | "cancelled"
  | "timed_out";

export interface Project {
  id: string;
  name: string;
  description: string;
  status: ProjectStatus;
  status_label_ru: string;
  previous_status: string | null;
  archived: boolean;
  favorite: boolean;
  collection_id: string | null;
  weapon_label: string | null;
  tags: string[];
  content_hash: string;
  created_at: string;
  updated_at: string;
  archived_at: string | null;
}

export interface ProjectList {
  items: Project[];
  total: number;
  groups: Array<{
    collection_id: string | null;
    collection_name: string | null;
    projects: Project[];
  }> | null;
}

export interface Job {
  id: string;
  job_type: string;
  priority: number;
  priority_name: string;
  status: JobStatus | string;
  project_id: string | null;
  pipeline_id: string | null;
  step_index: number | null;
  progress: number;
  message: string;
  error: string | null;
  attempt: number;
  result: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface Pipeline {
  id: string;
  project_id: string;
  kind: string;
  status: string;
  current_step: number;
  steps: Array<{ index: number; job_type: string; job_id: string | null; status: string | null }>;
  error: string | null;
  uses_stub_workers: true;
}

export interface ApiKey {
  id: string;
  provider: string;
  label: string;
  hint: string;
  created_at: string;
  updated_at: string;
}

export interface ApiError {
  error: string;
  message: string;
  details?: unknown;
}
