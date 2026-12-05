let accountOwner: string | null = null;
export function setWorkspaceOwner(owner: string | null) { accountOwner = owner; }

export interface ApiResult<T> {
  ok: boolean;
  status: number;
  data: T | null;
  parseError: boolean;
  networkError: boolean;
  aborted: boolean;
}

/**
 * Typed JSON fetch wrapper that distinguishes network errors, aborts, and invalid JSON
 * so callers can present truthful UI states without swallowing failures.
 */
export async function requestJson<T>(url: string, init?: RequestInit): Promise<ApiResult<T>> {
  try {
    const headers = new Headers(init?.headers);
    if (accountOwner && url.startsWith('/api/workspace/')) headers.set('X-Workspace-Owner',accountOwner);
    const res = await fetch(url, { ...init, headers, signal:init?.signal ? AbortSignal.any([init.signal, AbortSignal.timeout(60000)]) : AbortSignal.timeout(60000) });
    let data: T | null = null;
    let parseError = false;
    try {
      data = (await res.json()) as T;
    } catch {
      parseError = true;
    }
    return {
      ok: res.ok,
      status: res.status,
      data,
      parseError,
      networkError: false,
      aborted: false,
    };
  } catch (err: unknown) {
    const aborted = Boolean(err && typeof err === 'object' && (err as { name?: string }).name === 'AbortError');
    return {
      ok: false,
      status: 0,
      data: null,
      parseError: false,
      networkError: !aborted,
      aborted,
    };
  }
}
