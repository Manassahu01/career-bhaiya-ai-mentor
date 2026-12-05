import { checkedSources } from '../utils/storage';
import {
  CareerPlanRequestPayload,
  CareerPlanResponse,
  CareerProfileContextPayload,
  ChatErrorResponse,
  ChatSuccessResponse,
  ChatTurn,
  ExecutionMode,
  KnowledgeCatalogResponse,
  MentorSourceReference,
  MentorStatusResponse,
  WebSearchMode,
  WebSearchStatus,
} from '../types';
import { ApiResult, requestJson } from './apiClient';

export interface SendMentorPayloadOptions {
  signal?: AbortSignal;
  deadlines?: { firstMs: number; idleMs: number; totalMs: number };
  sessionId?: string;
  profileContext?: CareerProfileContextPayload;
  webSearch?: WebSearchMode;
}

export interface StreamSearchPayload {
  status: 'retrieving' | 'searching' | WebSearchStatus;
  execution_mode?: ExecutionMode;
  rag_source_count?: number;
  web_source_count?: number;
  sources?: MentorSourceReference[];
  web_sources?: MentorSourceReference[];
  disclosure?: string | null;
}

export interface StreamMetaPayload {
  sources?: MentorSourceReference[];
  web_sources?: MentorSourceReference[];
  grounding_mode?: string;
  execution_mode?: ExecutionMode;
  search_status?: WebSearchStatus;
  search_disclosure?: string | null;
}

export interface StreamHandlers {
  onSearch?: (search: StreamSearchPayload) => void;
  onMeta?: (meta: StreamMetaPayload) => void;
  onToken?: (text: string) => void;
}

export function fetchMentorStatus(): Promise<ApiResult<MentorStatusResponse>> {
  return requestJson<MentorStatusResponse>('/api/mentor/status');
}

export function fetchKnowledgeCatalog(filters?: {
  category?: string;
  topic?: string;
}): Promise<ApiResult<KnowledgeCatalogResponse>> {
  const params = new URLSearchParams();
  if (filters?.category) params.set('category', filters.category);
  if (filters?.topic) params.set('topic', filters.topic);
  const qs = params.toString();
  return requestJson<KnowledgeCatalogResponse>(qs ? `/api/knowledge?${qs}` : '/api/knowledge');
}

export function generateCareerPlan(
  payload: CareerPlanRequestPayload
): Promise<ApiResult<CareerPlanResponse & ChatErrorResponse>> {
  return requestJson<CareerPlanResponse & ChatErrorResponse>('/api/career-plan', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

function buildChatBody(
  message: string,
  history: ChatTurn[],
  options?: SendMentorPayloadOptions
): Record<string, unknown> {
  const payload: Record<string, unknown> = { message, history };
  if (options?.sessionId) {
    payload.session_id = options.sessionId;
  }
  if (options?.profileContext) {
    payload.profile_context = options.profileContext;
  }
  if (options?.webSearch && options.webSearch !== 'auto') {
    payload.web_search = options.webSearch;
  }
  return payload;
}

export function sendMentorMessage(
  message: string,
  history: ChatTurn[],
  signalOrOptions?: AbortSignal | SendMentorPayloadOptions
): Promise<ApiResult<ChatSuccessResponse & ChatErrorResponse>> {
  const opts: SendMentorPayloadOptions =
    signalOrOptions && 'aborted' in signalOrOptions ? { signal: signalOrOptions } : signalOrOptions || {};
  const fetchOpts: RequestInit = {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(buildChatBody(message, history, opts)),
  };
  if (opts.signal) {
    fetchOpts.signal = opts.signal;
  }
  return requestJson<ChatSuccessResponse & ChatErrorResponse>('/api/chat', fetchOpts);
}

export async function streamMentorMessage(
  message: string,
  history: ChatTurn[],
  handlers: StreamHandlers,
  options?: SendMentorPayloadOptions
): Promise<ApiResult<ChatSuccessResponse & ChatErrorResponse>> {
  const fetchOpts: RequestInit = {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(buildChatBody(message, history, options)),
  };
  const watchdog = new AbortController();
  let timedOut = false;
  const expire = () => { timedOut = true; watchdog.abort(); };
  let idleTimer = setTimeout(expire, options?.deadlines?.firstMs ?? 45000);
  const totalTimer = setTimeout(expire, options?.deadlines?.totalMs ?? 75000);
  fetchOpts.signal = options?.signal ? AbortSignal.any([options.signal, watchdog.signal]) : watchdog.signal;

  const signal = fetchOpts.signal;
  let reader: ReadableStreamDefaultReader<Uint8Array> | undefined;
  const cancelReader = () => { void reader?.cancel?.().catch(() => {}); };
  signal.addEventListener('abort', cancelReader);
  try {
    const res = await fetch('/api/chat/stream', fetchOpts);
    signal.throwIfAborted();
    const contentType = res.headers?.get?.('content-type') || '';

    if (!res.ok || !contentType.includes('text/event-stream') || !res.body?.getReader) {
      let data: (ChatSuccessResponse & ChatErrorResponse) | null = null;
      let parseError = false;
      try {
        data = (await res.json()) as ChatSuccessResponse & ChatErrorResponse;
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
    }

    reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let finalDone: (ChatSuccessResponse & ChatErrorResponse) | null = null;
    let streamError: { status: number; code: string; message: string; interrupted?: boolean } | null = null;
    let receivedAnyToken = false;

    const processEventBlock = (block: string) => {
      const lines = block.split('\n');
      let eventName = 'message';
      const dataLines: string[] = [];
      for (const rawLine of lines) {
        const line = rawLine.replace(/\r$/, '');
        if (line.startsWith('event:')) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith('data:')) {
          dataLines.push(line.slice(5).trim());
        }
      }
      if (dataLines.length === 0) return;
      const parsed = JSON.parse(dataLines.join('\n')) as Record<string, unknown>;
      if (!parsed || typeof parsed !== 'object' ||
          eventName === 'token' && typeof parsed.text !== 'string' ||
          eventName === 'done' && (typeof parsed.reply !== 'string' || !parsed.reply.trim()))
        throw new SyntaxError('Invalid assistant frame');
      clearTimeout(idleTimer);
      idleTimer = setTimeout(expire, options?.deadlines?.idleMs ?? 30000);
      if (eventName === 'search') {
        handlers.onSearch?.({
          status: typeof parsed.status === 'string' ? (parsed.status as StreamSearchPayload['status']) : 'skipped',
          execution_mode:
            typeof parsed.execution_mode === 'string' ? (parsed.execution_mode as ExecutionMode) : undefined,
          rag_source_count: typeof parsed.rag_source_count === 'number' ? parsed.rag_source_count : 0,
          web_source_count: typeof parsed.web_source_count === 'number' ? parsed.web_source_count : 0,
          sources: checkedSources(parsed.sources),
          web_sources: checkedSources(parsed.web_sources, true),
          disclosure: typeof parsed.disclosure === 'string' ? parsed.disclosure : null,
        });
      } else if (eventName === 'meta') {
        handlers.onMeta?.({
          sources: checkedSources(parsed.sources),
          web_sources: checkedSources(parsed.web_sources, true),
          grounding_mode: typeof parsed.grounding_mode === 'string' ? parsed.grounding_mode : undefined,
          execution_mode:
            typeof parsed.execution_mode === 'string' ? (parsed.execution_mode as ExecutionMode) : undefined,
          search_status:
            typeof parsed.search_status === 'string' ? (parsed.search_status as WebSearchStatus) : undefined,
          search_disclosure: typeof parsed.search_disclosure === 'string' ? parsed.search_disclosure : null,
        });
      } else if (eventName === 'token') {
        if (typeof parsed.text === 'string' && parsed.text) {
          receivedAnyToken = true;
          handlers.onToken?.(parsed.text);
        }
      } else if (eventName === 'done') {
        finalDone = parsed as unknown as ChatSuccessResponse & ChatErrorResponse;
      } else if (eventName === 'error') {
        streamError = {
          status: typeof parsed.status_code === 'number' ? parsed.status_code : 503,
          code: typeof parsed.code === 'string' ? parsed.code : 'provider_unavailable',
          message:
            typeof parsed.message === 'string'
              ? parsed.message
              : 'The assistant is temporarily unavailable. Please try again in a moment.',
          interrupted: Boolean(parsed.interrupted) || receivedAnyToken,
        };
      }
    };

    while (true) {
      const { value, done } = await reader.read();
      signal.throwIfAborted();
      if (value) {
        buffer += decoder.decode(value, { stream: true });
        buffer = buffer.replace(/\r\n/g, '\n');
        if (buffer.length > 512000) throw new SyntaxError('Oversized assistant frame');
        let sepIdx = buffer.indexOf('\n\n');
        while (sepIdx !== -1 && !finalDone && !streamError) {
          const block = buffer.slice(0, sepIdx);
          buffer = buffer.slice(sepIdx + 2);
          if (block.trim()) processEventBlock(block);
          sepIdx = buffer.indexOf('\n\n');
        }
      }
      if (done || finalDone || streamError) break;
    }
    if (!finalDone && !streamError && buffer.trim()) {
      processEventBlock(buffer);
    }

    if (streamError) {
      const err = streamError as {
        status: number;
        code: string;
        message: string;
        interrupted?: boolean;
      };
      return {
        ok: false,
        status: err.status,
        data: {
          success: false,
          detail: err.message,
          error: {
            code: err.code,
            message: err.message,
            interrupted: err.interrupted,
          },
        } as ChatSuccessResponse & ChatErrorResponse,
        parseError: false,
        networkError: false,
        aborted: false,
      };
    }

    if (!finalDone) {
      return {
        ok: false,
        status: receivedAnyToken ? 503 : 502,
        data: receivedAnyToken
          ? ({
              success: false,
              detail: 'The streamed response ended unexpectedly before completion.',
              error: {
                code: 'stream_interrupted',
                message: 'The streamed response was interrupted before completion. Press Retry for a fresh answer.',
                interrupted: true,
              },
            } as ChatSuccessResponse & ChatErrorResponse)
          : null,
        parseError: !receivedAnyToken,
        networkError: false,
        aborted: false,
      };
    }

    return { ok: true, status: 200, data: finalDone, parseError: false, networkError: false, aborted: false };
  } catch (err: unknown) {
    if (timedOut) {
      return { ok: false, status: 504, data: { success: false, error: { code: 'stream_interrupted',
        message: 'The assistant stopped responding. Your partial answer is available. Retry when ready.', interrupted: true } } as ChatSuccessResponse & ChatErrorResponse,
        parseError: false, networkError: false, aborted: false };
    }
    if (err instanceof SyntaxError)
      return { ok: false, status: 502, data: null, parseError: true, networkError: false, aborted: false };
    const aborted = signal.aborted || Boolean(err && typeof err === 'object' && (err as { name?: string }).name === 'AbortError');
    return {
      ok: false,
      status: 0,
      data: null,
      parseError: false,
      networkError: !aborted,
      aborted,
    };
  } finally {
    clearTimeout(idleTimer);
    clearTimeout(totalTimer);
    signal.removeEventListener('abort', cancelReader);
    cancelReader();
    watchdog.abort();
  }
}
