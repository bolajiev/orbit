export type TaskStatus =
  | "queued"
  | "planning"
  | "awaiting_approval"
  | "running"
  | "retrying"
  | "completed"
  | "failed"
  | "cancelled";

export type StepStatus =
  | "pending"
  | "running"
  | "awaiting_approval"
  | "completed"
  | "retrying"
  | "failed"
  | "skipped"
  | "cancelled";

export interface User {
  id: string;
  email: string;
  display_name: string | null;
  created_at: string;
}

export interface Project {
  id: string;
  user_id: string;
  name: string;
  description: string | null;
  created_at: string;
  updated_at: string;
  task_count?: number;
  active_task_count?: number;
}

export interface Artifact {
  id: string;
  user_id: string;
  task_id: string;
  filename: string;
  title: string | null;
  mime_type: string;
  storage_path: string;
  size_bytes: number;
  created_at: string;
  task_objective?: string;
}

export interface PlanStep {
  id: string;
  description: string;
  tool: string;
  arguments: Record<string, unknown>;
  expected_output: string;
  depends_on: string[];
  risk: "read" | "local_write" | "external_write" | "destructive" | string;
  max_attempts: number;
  timeout_seconds: number;
}

export interface TaskPlan {
  objective: string;
  deliverable: { type: string; title: string };
  steps: PlanStep[];
  notes?: string[];
}

export interface Interpreted {
  objective: string;
  deliverable: { type: string; title: string };
  constraints: string[];
  ambiguities: string[];
  risk_indicators: string[];
  requires_clarification: boolean;
  signals?: Record<string, boolean>;
}

export interface MemoryItem {
  id: string;
  user_id?: string;
  project_id: string | null;
  project_name?: string | null;
  memory_type: "long_term" | "episodic" | "working" | string;
  content: string;
  source_task_id: string | null;
  source_task_objective?: string | null;
  metadata?: Record<string, unknown> | null;
  created_at: string;
  updated_at?: string;
  expires_at?: string | null;
}

export interface TaskSummary {
  id: string;
  user_id: string;
  project_id: string | null;
  project_name?: string | null;
  objective: string;
  status: TaskStatus;
  interpreted?: Interpreted | null;
  memory_context?: {
    memories: Array<Partial<MemoryItem> & { score?: number; content: string }>;
    context_text: string;
    count: number;
  } | null;
  plan?: TaskPlan | null;
  result_summary: string | null;
  error_code: string | null;
  error_message: string | null;
  execution_mode: string;
  timezone?: string | null;
  cancel_requested: boolean;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  updated_at: string;
  step_count?: number;
  completed_steps?: number;
  artifact_count?: number;
  pending_approvals?: number;
}

export interface TaskStep {
  id: string;
  task_id: string;
  key: string;
  step_key?: string;
  sequence: number;
  description: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  risk: string;
  depends_on: string[];
  expected_output: string | null;
  timeout_seconds: number;
  max_attempts: number;
  status: StepStatus;
  attempt_count: number;
  in_flight: boolean;
  idempotency_key?: string | null;
  result: Record<string, any> | null;
  error_code: string | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
}

export interface Approval {
  id: string;
  task_id: string;
  step_id: string | null;
  action_summary: string;
  action_hash: string;
  target: string | null;
  status: "pending" | "approved" | "rejected" | "cancelled" | "superseded" | string;
  resolved_at: string | null;
  created_at: string;
}

export interface TaskDetail extends TaskSummary {
  steps: TaskStep[];
  approvals: Approval[];
  artifacts: Artifact[];
  usage: { input_tokens: number; output_tokens: number; estimated_cost: number };
  latest_event_seq: number;
}

export interface TaskEvent {
  seq: number;
  id?: string;
  event_id?: string;
  task_id: string;
  event_type: string;
  payload: Record<string, any>;
  created_at?: string;
  timestamp?: string;
}

export interface TaskEventEnvelope {
  seq: number;
  event_id: string;
  task_id: string;
  event_type: string;
  timestamp: string;
  payload: Record<string, any>;
}

export interface Schedule {
  id: string;
  user_id: string;
  name: string | null;
  task_template: {
    objective?: string;
    project_id?: string | null;
    execution_mode?: string;
  };
  project_name?: string | null;
  schedule_expression: string;
  timezone: string;
  enabled: boolean;
  next_run_at: string | null;
  last_run_at: string | null;
  last_task_id?: string | null;
  created_at: string;
  updated_at: string;
  automation_name?: string | null;
  automation_status: string;
  automation_detail?: string | null;
  kind: "cron" | "once" | string;
  runs?: Array<Record<string, any>>;
}

export interface ConnectorEntry {
  name: string;
  provider: string;
  display_name: string;
  connection_id: string | null;
  status: string;
  gateway_base_url: string | null;
  usage_snippet?: string | null;
  setup_url?: string | null;
  manage_url?: string | null;
  access_reason?: string | null;
  request_scopes_url?: string | null;
  scopes?: string[];
  capabilities: string[];
  supported_tools: string[];
  next_step?: string | null;
  description?: string | null;
  provider_account_name?: string | null;
  custom_test_path?: string | null;
  upstream_host?: string | null;
}

export interface IntegrationCatalogItem {
  name: string;
  display_name: string;
  capabilities: string[];
  supported_tools: string[];
  test_operation: string;
}

export interface IntegrationResponse {
  mode: string;
  source: string | null;
  checked_at: string;
  error: string | null;
  connections: ConnectorEntry[];
  restricted: ConnectorEntry[];
  available: ConnectorEntry[];
  last_checks: Record<
    string,
    { status: string; detail: string; upstream_status: number | null; created_at: string }
  >;
  catalog: IntegrationCatalogItem[];
  setup_help: { discovery_command: string; list_endpoint: string; note: string };
}

export interface ActivityEvent {
  seq: number;
  event_id: string;
  task_id: string;
  event_type: string;
  timestamp: string;
  task_objective: string;
  payload: Record<string, any>;
}

export interface AgentStatus {
  runtime_status: string;
  version: string;
  time: string;
  current_task_count: number;
  queue_count: number;
  active_tasks: Array<{ id: string; status: string; objective: string }>;
  task_counts: Record<string, number>;
  last_successful_execution: {
    task_id: string;
    objective: string;
    completed_at: string | null;
    result_summary: string;
  } | null;
  connector_health: {
    mode: string;
    source: string | null;
    checked_at: string;
    connected: string[];
    restricted: string[];
    available: string[];
    error: string | null;
    status: string;
  };
  connector_gateway: string;
  scheduler: {
    enabled_schedules: number;
    total_schedules: number;
    sprite_automations_registered: number;
    local_scheduler_enabled: boolean;
    sprite_automations_configured: boolean;
  };
  settings: {
    app_env: string;
    version: string;
    planner_mode: string;
    llm_configured: boolean;
    model_name: string | null;
    limits: {
      max_steps: number;
      max_attempts: number;
      max_concurrent_tasks: number;
      tool_timeout_seconds: number;
      task_timeout_seconds: number;
    };
    research: { max_sources: number; timeout_seconds: number };
    scheduler: {
      local_scheduler_enabled: boolean;
      sprite_automations_configured: boolean;
    };
    connector_gateway_configured: boolean;
  };
}
