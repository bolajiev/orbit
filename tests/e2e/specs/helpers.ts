import { expect, type APIRequestContext, type BrowserContext, type Page } from "@playwright/test";

export const E2E_PASSWORD = "orbit-e2e-password-123";
export const GATEWAY_URL = process.env.ORBIT_E2E_GATEWAY_URL || "http://127.0.0.1:8099";
export const DASHBOARD_URL = process.env.ORBIT_DASHBOARD_URL || "http://127.0.0.1:3010";

export function uniqueEmail(prefix = "e2e"): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.com`;
}

export interface RegisteredUser {
  email: string;
  password: string;
  csrf: string;
  userId: string;
}

export async function apiRegister(
  request: APIRequestContext,
  email: string = uniqueEmail(),
  displayName = "E2E User",
): Promise<RegisteredUser> {
  const res = await request.post("/api/auth/register", {
    data: { email, password: E2E_PASSWORD, display_name: displayName },
  });
  expect(res.status(), await res.text()).toBe(201);
  const body = await res.json();
  return { email, password: E2E_PASSWORD, csrf: body.csrf_token, userId: body.user.id };
}

export async function apiLogin(
  request: APIRequestContext,
  email: string,
  password: string = E2E_PASSWORD,
): Promise<string> {
  const res = await request.post("/api/auth/login", { data: { email, password } });
  expect(res.status(), await res.text()).toBe(200);
  const body = await res.json();
  return body.csrf_token as string;
}

export async function apiCreateProject(
  request: APIRequestContext,
  csrf: string,
  name: string,
  description = "Project context for browser tests",
): Promise<{ id: string; name: string }> {
  const res = await request.post("/api/projects", {
    headers: { "X-CSRF-Token": csrf },
    data: { name, description },
  });
  expect(res.status(), await res.text()).toBe(201);
  return (await res.json()).project;
}

export async function apiCreateMemory(
  request: APIRequestContext,
  csrf: string,
  content: string,
  projectId?: string,
): Promise<void> {
  const res = await request.post("/api/memory", {
    headers: { "X-CSRF-Token": csrf },
    data: { content, project_id: projectId || null },
  });
  expect(res.status(), await res.text()).toBe(201);
}

export async function apiCreateTask(
  request: APIRequestContext,
  csrf: string,
  objective: string,
  projectId?: string,
): Promise<{ id: string }> {
  const res = await request.post("/api/tasks", {
    headers: { "X-CSRF-Token": csrf },
    data: { objective, project_id: projectId || null },
  });
  expect(res.status(), await res.text()).toBe(201);
  return res.json();
}

export async function waitForTaskStatus(
  request: APIRequestContext,
  taskId: string,
  status: string,
  timeoutMs = 30_000,
): Promise<any> {
  const deadline = Date.now() + timeoutMs;
  let last: any = null;
  while (Date.now() < deadline) {
    const res = await request.get(`/api/tasks/${taskId}`);
    if (res.status() === 200) {
      last = await res.json();
      if (last.status === status) return last;
    }
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(
    `Task ${taskId} did not reach ${status}; last=${last?.status} error=${last?.error_message}`,
  );
}

export function watchPageErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (err) => errors.push(`pageerror: ${err.message}`));
  page.on("console", (msg) => {
    if (msg.type() === "error") {
      const text = msg.text();
      // Expected auth checks (unauthenticated redirect, wrong-password login) produce 401s.
      if (text.includes("status of 401") || text.includes("status of 403")) return;
      if (!text.includes("favicon")) errors.push(`console: ${text}`);
    }
  });
  return errors;
}

export async function resetGatewayLog(request: APIRequestContext): Promise<void> {
  const res = await request.post(`${GATEWAY_URL}/__reset`);
  expect(res.ok(), "Gateway stub must be running for connector UI tests").toBeTruthy();
}

export async function gatewayLog(request: APIRequestContext): Promise<any[]> {
  const res = await request.get(`${GATEWAY_URL}/__log`);
  expect(res.ok()).toBeTruthy();
  return (await res.json()).requests || [];
}

export async function loginViaApiIntoContext(
  context: BrowserContext,
  email: string,
  password: string = E2E_PASSWORD,
): Promise<string> {
  const res = await context.request.post(`${DASHBOARD_URL}/api/auth/login`, {
    data: { email, password },
  });
  expect(res.status(), await res.text()).toBe(200);
  return (await res.json()).csrf_token as string;
}
