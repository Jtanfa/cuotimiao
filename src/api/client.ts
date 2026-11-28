/** 后端统一响应：{ code, msg, data } */
export interface ApiResponse<T> {
  code: number;
  msg: string;
  data: T;
}

export class ApiError extends Error {
  readonly code: number;
  readonly status: number;
  readonly data: unknown;

  constructor(message: string, code: number, status: number, data?: unknown) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.data = data;
  }
}

const DEFAULT_BASE_URL = "http://127.0.0.1:8100/api/v1";

/** 开发默认连本机 8100；打包后可用 VITE_API_BASE_URL 指向线上地址 */
export const API_BASE_URL = (
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? DEFAULT_BASE_URL
).replace(/\/+$/, "");

type QueryValue = string | number | boolean | null | undefined;

function buildQuery(params?: Record<string, QueryValue>) {
  if (!params) return "";
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export async function request<T>(
  path: string,
  options: {
    method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
    query?: Record<string, QueryValue>;
    body?: unknown;
    form?: FormData;
    signal?: AbortSignal;
  } = {},
): Promise<T> {
  const { method = "GET", query, body, form, signal } = options;
  const headers: Record<string, string> = { Accept: "application/json" };
  let payload: BodyInit | undefined;

  if (form) {
    payload = form;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}${buildQuery(query)}`, {
      method,
      headers,
      body: payload,
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError("连不上后端服务，请确认后端已启动", 0, 0);
  }

  let result: ApiResponse<T> | null = null;
  try {
    result = (await response.json()) as ApiResponse<T>;
  } catch {
    result = null;
  }

  if (!response.ok || !result || result.code !== 0) {
    const message =
      result?.msg ||
      (response.status === 403
        ? "没有访问权限（HTTP 403）"
        : `请求失败（HTTP ${response.status}）`);
    throw new ApiError(message, result?.code ?? response.status, response.status, result?.data);
  }

  return result.data;
}
