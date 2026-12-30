import { getToken, setToken } from "./session";
import type {
  DocumentItem, DocumentListResponse, ErrorResponse, IngestionJob, LoginRequest,
  QueryRequest, QueryResponse, RegisterRequest, TokenResponse, User, Visibility,
} from "./types";

// Every API call goes through this single base URL.
const BASE_URL = (import.meta.env.VITE_API_URL || "/api").replace(/\/+$/, "");
const UNREACHABLE = "Cannot reach the API. Make sure the FastAPI server is running at http://127.0.0.1:8000, then try again.";

export class ApiError extends Error {
  constructor(message: string, public status: number, public requestId?: string) {
    super(message);
    this.name = "ApiError";
  }
}

let expiredHandler: (() => void) | null = null;
export function onSessionExpired(handler: (() => void) | null): void {
  expiredHandler = handler;
}

async function makeError(response: Response, token: string): Promise<ApiError> {
  let body: unknown = null;
  try { body = await response.json(); } catch { /* Proxy errors may have no body. */ }

  const status = response.status;
  const error = body && typeof body === "object" ? body as Partial<ErrorResponse> & { detail?: unknown } : {};

  if (status === 401 && token && token === getToken()) {
    setToken("");
    expiredHandler?.();
  }
  if (status === 429) {
    return new ApiError("Too many requests. Please wait a minute and try again.", status);
  }

  let message = typeof error.message === "string" ? error.message : "";

  // Pydantic request-validation errors (422) use FastAPI's default { detail: [...] } format.
  if (!message && Array.isArray(error.detail)) {
    message = error.detail.map((item: { loc?: unknown[]; msg?: string }) => {
      const field = item.loc?.filter((part) => part !== "body").join(".");
      return field ? field + ": " + (item.msg ?? "Invalid value") : item.msg ?? "Invalid value";
    }).join("; ");
  } else if (!message && typeof error.detail === "string") {
    message = error.detail;
  }

  const isProxyFailure = [500, 502, 503, 504].includes(status) && !error.error_code;
  if (!message) {
    message = isProxyFailure ? UNREACHABLE : "Request failed (" + status + "). Please try again.";
  }
  return new ApiError(message, status, error.request_id);
}

async function request<T>(path: string, options: RequestInit = {}, authenticated = true): Promise<T> {
  const token = authenticated ? getToken() : "";
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", "Bearer " + token);
  if (typeof options.body === "string") headers.set("Content-Type", "application/json");
  // For FormData, let the browser set the multipart Content-Type and boundary.

  let response: Response;
  try {
    response = await fetch(BASE_URL + path, { ...options, headers });
  } catch {
    throw new ApiError(UNREACHABLE, 0);
  }
  if (!response.ok) throw await makeError(response, token);
  if (response.status === 204) return undefined as T;
  try {
    return await response.json() as T;
  } catch {
    throw new ApiError("The API returned an unexpected response. Check the frontend API configuration.", response.status);
  }
}

function post<T>(path: string, body?: unknown, authenticated = true): Promise<T> {
  return request<T>(path, {
    method: "POST",
    body: body === undefined ? undefined : body instanceof FormData ? body : JSON.stringify(body),
  }, authenticated);
}

export const api = {
  login: (body: LoginRequest) => post<TokenResponse>("/auth/login", body, false),
  register: (body: RegisterRequest) => post<TokenResponse>("/auth/register", body, false),
  me: () => request<User>("/auth/me"),

  async listDocuments(): Promise<DocumentItem[]> {
    const documents: DocumentItem[] = [];
    const limit = 100; // The backend allows at most 100 documents per page.
    while (true) {
      const page = await request<DocumentListResponse>(
        "/documents?limit=" + limit + "&offset=" + documents.length,
      );
      documents.push(...page.items);
      if (documents.length >= page.total || page.items.length === 0) return documents;
    }
  },

  upload(file: File, visibility: Visibility): Promise<DocumentItem> {
    const form = new FormData();
    form.append("file", file);
    form.append("visibility", visibility);
    // Upload returns 201 for both new and duplicate documents; check "deduplicated".
    return post<DocumentItem>("/documents", form);
  },

  status: (id: string) => request<IngestionJob>("/documents/" + encodeURIComponent(id) + "/status"),
  reindex: (id: string) => post<IngestionJob>("/documents/" + encodeURIComponent(id) + "/reindex"),
  delete: (id: string) => request<void>("/documents/" + encodeURIComponent(id), { method: "DELETE" }),
  query: (body: QueryRequest) => post<QueryResponse>("/query", body),
};

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong. Please try again.";
}
