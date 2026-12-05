import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, fireEvent, waitFor } from '@testing-library/react';
import App from '../src/app/App';
import readyFx from './fixtures/ready.json';
import modelInfoFx from './fixtures/model_info.json';
import predictFullFx from './fixtures/predict_full.json';

type MockRoute =
  | { status: number; body?: unknown }
  | ((init: RequestInit) => Promise<{ status: number; body?: unknown }> | { status: number; body?: unknown });

const ok = (body: unknown) => ({ status: 200, body });
const healthy = (extra: Record<string, MockRoute> = {}): Record<string, MockRoute> => ({
  '/health': ok(readyFx),
  '/model-info': ok(modelInfoFx),
  '/predict': ok(predictFullFx),
  ...extra,
});

function installMockFetch(routes: Record<string, MockRoute>) {
  const calls: { url: string; body: Record<string, unknown> | null }[] = [];
  vi.stubGlobal('fetch', async (url: string | URL, init: RequestInit = {}) => {
    const pathKey = String(url).split('?')[0];
    const route = routes[pathKey];
    calls.push({ url: String(url), body: init.body ? JSON.parse(String(init.body)) : null });
    if (!route) throw new TypeError(`no route in test: ${url}`);
    if (init.signal?.aborted) {
      const err = new Error('The operation was aborted.');
      err.name = 'AbortError';
      throw err;
    }
    const resolved = typeof route === 'function' ? await route(init) : route;
    if (init.signal?.aborted) {
      const err = new Error('The operation was aborted.');
      err.name = 'AbortError';
      throw err;
    }
    return {
      ok: resolved.status >= 200 && resolved.status < 300,
      status: resolved.status,
      json: async () => JSON.parse(JSON.stringify(resolved.body)),
    } as Response;
  });
  return calls;
}

const normText = (el: Element | null) => (el?.textContent ?? '').replace(/\s+/g, ' ').trim();

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('AI Student Mentor & Workspace UI Flows', () => {
  it('renders mentor UI, isolates /api/chat from simulator inputs, and handles 503 retry and 422 errors safely', async () => {
    let chatCalls = 0;
    const calls = installMockFetch(
      healthy({
        '/api/chat': init => {
          chatCalls++;
          const payload = JSON.parse(String(init.body));
          if (payload.message.includes('fail503')) {
            return {
              status: 503,
              body: {
                success: false,
                detail: 'Not configured',
                error: { code: 'provider_unavailable', message: 'Set GEMINI_API_KEY in .env' },
              },
            };
          }
          if (payload.message.includes('fail422')) {
            return {
              status: 422,
              body: {
                success: false,
                detail: [{ loc: ['body', 'message'], msg: 'Value error, message must not be empty', type: 'value_error' }],
                error: { code: 'invalid_input', message: 'One or more inputs are missing or outside the accepted range.' },
              },
            };
          }
          return ok({
            reply:
              'Structured study plan for Data Analyst: 1. SQL 2. Python 3. Power BI <script>window.__chat_xss=1</script> ' +
              'A'.repeat(2400),
            success: true,
            model: 'gemini-3.8-flash',
          });
        },
      })
    );

    const { container } = render(<App />);
    await waitFor(() => expect(normText(container.querySelector('#statusText'))).toBe('Model online'));

    expect(normText(container.querySelector('#chat-h'))).toMatch(/AI Career Assistant|Student (Support|Career) Assistant/);
    expect(container.querySelector('#geminiBadge')).toBeNull();
    expect(container.querySelectorAll('[data-prompt]').length).toBeGreaterThanOrEqual(15);
    expect(normText(container.querySelector('#chatPrivacyNotice'))).toMatch(/Educational mentorship only/i);

    fireEvent.click(container.querySelectorAll('[data-prompt]')[1]);
    await waitFor(() => expect(chatCalls).toBe(1));
    await waitFor(() => expect(container.querySelectorAll('#chatLog .chat-bubble')).toHaveLength(3));

    expect((window as unknown as { __chat_xss?: unknown }).__chat_xss).toBeUndefined();
    expect(container.querySelectorAll('#chatLog script')).toHaveLength(0);
    const sentChat = calls.find(c => c.url === '/api/chat')?.body ?? {};
    expect(Object.keys(sentChat)).toEqual(['message', 'history']);
    expect(sentChat).not.toHaveProperty('study_hours');
    expect(sentChat).not.toHaveProperty('branch');

    const input = container.querySelector<HTMLTextAreaElement>('#chatInput')!;
    fireEvent.change(input, { target: { value: 'please fail503 now' } });
    fireEvent.submit(container.querySelector('#chatForm')!);

    await waitFor(() => expect(container.querySelector<HTMLElement>('#chatError')?.hidden).toBe(false));
    expect(normText(container.querySelector('#chatErrorText'))).toMatch(/temporarily unavailable/);
    expect(container.querySelector<HTMLElement>('#chatRetry')?.hidden).toBe(false);
    expect(input.value).toBe('please fail503 now');

    const bubbleCountBeforeRetry = container.querySelectorAll('#chatLog .chat-bubble').length;
    fireEvent.click(container.querySelector('#chatRetry')!);
    await waitFor(() => expect(chatCalls).toBe(3));
    await waitFor(() => expect(container.querySelector<HTMLButtonElement>('#chatSend')?.disabled).toBe(false));
    expect(container.querySelectorAll('#chatLog .chat-bubble')).toHaveLength(bubbleCountBeforeRetry);

    const retryPayload = calls.filter(c => c.url === '/api/chat').at(-1)?.body as {
      history: { content: string }[];
    };
    expect(retryPayload.history).toHaveLength(2);
    expect(retryPayload.history[1].content.length).toBeLessThanOrEqual(2000);

    fireEvent.change(input, { target: { value: 'please fail422 now' } });
    fireEvent.submit(container.querySelector('#chatForm')!);
    await waitFor(() => expect(chatCalls).toBe(4));
    await waitFor(() => expect(container.querySelector<HTMLElement>('#chatError')?.hidden).toBe(false));
    expect(normText(container.querySelector('#chatErrorText'))).not.toMatch(/outside the accepted range/);
    expect(normText(container.querySelector('#chatErrorText'))).toMatch(/Invalid chat message/);
    expect(container.querySelector<HTMLElement>('#chatRetry')?.hidden).toBe(true);

    fireEvent.click(container.querySelector('#chatClear')!);
    expect(container.querySelectorAll('#chatLog .chat-bubble').length).toBeGreaterThan(1);
    fireEvent.click(document.querySelector('.modal-dialog__actions .btn--danger')!);
    expect(container.querySelectorAll('#chatLog .chat-bubble')).toHaveLength(1);
    expect(container.querySelector<HTMLElement>('#chatError')?.hidden).toBe(true);
  });

  it('supports theme toggle, view switcher, 5-domain compass, safe markdown, stop abort, and new chat', async () => {
    let resolveSlowChat: (() => void) | undefined;
    let chatCalls = 0;
    const richMarkdownReply = [
      '# SQL & Python Study Plan',
      '## Week 1: Core Concepts',
      '### Daily Routine',
      '#### Key Focus Areas',
      'Use **active recall** and *spaced repetition* with `SELECT` queries. Visit [Gemini Docs](https://ai.google.dev/gemini-api/docs/models) or [bad](javascript:alert(1)).',
      '',
      '> Consistency beats cramming before semester exams.',
      '',
      '- Master **INNER JOIN** and **LEFT JOIN**',
      '  - Practice on sample tables',
      '- Write clean functions',
      '',
      '1. First step',
      '2. Second step',
      '',
      '| Topic | Hours |',
      '| --- | --- |',
      '| SQL | 10 |',
      '| Python | 12 |',
      '',
      '```python',
      'def greet(name: str) -> str:',
      '    return f"Hello, {name} <script>window.__code_xss=1</script>"',
      '```',
    ].join('\n');

    installMockFetch(
      healthy({
        '/api/chat': init => {
          chatCalls++;
          const payload = JSON.parse(String(init.body));
          if (payload.message.includes('slow_request')) {
            return new Promise(res => {
              resolveSlowChat = () =>
                res(ok({ reply: 'Should be aborted', success: true, model: 'gemini-3.8-flash' }));
            });
          }
          return ok({ web_sources: [{ title: 'Docs', source_id: 'web-1', category: 'web', url: 'https://ai.google.dev/gemini-api/docs/models' }],
            reply: richMarkdownReply + '\n[Unknown](https://example.org)', success: true, model: 'gemini-3.8-flash' });
        },
      })
    );

    const { container } = render(<App />);
    await waitFor(() => expect(normText(container.querySelector('#statusText'))).toBe('Model online'));

    expect(document.documentElement.getAttribute('data-theme')).toBe('light');
    expect(normText(container.querySelector('#themeToggleLabel'))).toBe('Light');
    fireEvent.click(container.querySelector('#themeToggle')!);
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark');
    expect(normText(container.querySelector('#themeToggleLabel'))).toBe('Dark');
    fireEvent.click(container.querySelector('#themeToggle')!);
    expect(document.documentElement.getAttribute('data-theme')).toBe('light');

    fireEvent.click(container.querySelector('[data-view-tab="overview"]')!);
    expect(document.body.dataset.activeView).toBe('overview');
    fireEvent.click(container.querySelector('[data-view-tab="simulator"]')!);
    expect(document.body.dataset.activeView).toBe('simulator');

    const domainTabs = [...container.querySelectorAll<HTMLElement>('[data-domain-tab]')];
    expect(domainTabs.map(b => b.dataset.domainTab)).toEqual(['academic', 'career', 'exam', 'growth', 'wellbeing']);
    fireEvent.click(domainTabs[2]);
    expect(container.querySelector<HTMLElement>('[data-domain-pane="exam"]')?.hidden).toBe(false);
    expect(container.querySelector<HTMLElement>('[data-domain-pane="academic"]')?.hidden).toBe(true);

    fireEvent.click(container.querySelector('[data-domain-pane="exam"] [data-launch-prompt]')!);
    expect(document.body.dataset.activeView).toBe('mentor');
    await waitFor(() => expect(chatCalls).toBe(1));
    await waitFor(() => expect(container.querySelectorAll('#chatLog .chat-bubble--ai')).toHaveLength(2));

    const catTabs = [...container.querySelectorAll<HTMLElement>('[data-cat-tab]')];
    expect(catTabs.map(b => b.dataset.catTab)).toEqual(['academic', 'career', 'exam', 'growth', 'wellbeing']);
    expect(container.querySelectorAll('[data-prompt]')).toHaveLength(15);

    const aiBubble = container.querySelectorAll('#chatLog .chat-bubble--ai')[1];
    expect(aiBubble.querySelector('.chat-copy-reply-btn')).not.toBeNull();
    const aiBody = aiBubble.querySelector('.md-body')!;
    expect(aiBody.querySelector('h1')).not.toBeNull();
    expect(aiBody.querySelector('h2')).not.toBeNull();
    expect(aiBody.querySelector('h3')).not.toBeNull();
    expect(aiBody.querySelector('h4')).not.toBeNull();
    expect(aiBody.querySelector('strong')).not.toBeNull();
    expect(aiBody.querySelector('em')).not.toBeNull();
    expect(aiBody.querySelector('code.md-inline-code')).not.toBeNull();
    expect(aiBody.querySelector('blockquote')).not.toBeNull();
    expect(aiBody.querySelector('ul ul')).not.toBeNull();
    expect(aiBody.querySelector('ol')).not.toBeNull();
    expect(aiBody.querySelectorAll('table.md-table tbody tr')).toHaveLength(2);
    expect(aiBody.querySelector('.md-code-block pre code')).not.toBeNull();
    expect(normText(aiBody.querySelector('.md-code-lang'))).toBe('python');
    expect(aiBody.querySelector('.md-copy-btn')).not.toBeNull();
    expect(aiBody.querySelectorAll('a[href^="https://"]')).toHaveLength(1);
    expect(aiBody.querySelector('a[href^="https://example.org"]')).toBeNull();
    expect(aiBody.querySelectorAll('a[href^="javascript:"]')).toHaveLength(0);
    expect((window as unknown as { __code_xss?: unknown }).__code_xss).toBeUndefined();
    expect(container.querySelectorAll('#chatLog script')).toHaveLength(0);

    const input = container.querySelector<HTMLTextAreaElement>('#chatInput')!;
    fireEvent.change(input, { target: { value: 'slow_request please stop' } });
    fireEvent.submit(container.querySelector('#chatForm')!);
    await waitFor(() => expect(container.querySelector<HTMLElement>('#chatStop')?.hidden).toBe(false));
    fireEvent.click(container.querySelector('#chatStop')!);
    resolveSlowChat?.();
    await waitFor(() => expect(container.querySelector<HTMLButtonElement>('#chatSend')?.disabled).toBe(false));
    expect(container.querySelector<HTMLElement>('#chatError')?.hidden).toBe(true);
    expect(input.value).toBe('slow_request please stop');

    fireEvent.click(container.querySelector('#chatNew')!);
    expect(container.querySelectorAll('#chatLog .chat-bubble')).toHaveLength(1);
  });

  it('prevents duplicate concurrent /api/chat submissions', async () => {
    let resolveChat: (() => void) | undefined;
    let chatCalls = 0;
    installMockFetch(
      healthy({
        '/api/chat': () => {
          chatCalls++;
          return new Promise(res => {
            resolveChat = () => res(ok({ reply: 'Delayed reply', success: true, model: 'gemini-3.8-flash' }));
          });
        },
      })
    );

    const { container } = render(<App />);
    await waitFor(() => expect(normText(container.querySelector('#statusText'))).toBe('Model online'));

    const input = container.querySelector<HTMLTextAreaElement>('#chatInput')!;
    fireEvent.change(input, { target: { value: 'First question' } });
    fireEvent.submit(container.querySelector('#chatForm')!);
    await waitFor(() => expect(chatCalls).toBe(1));

    expect(container.querySelector<HTMLButtonElement>('#chatSend')?.disabled).toBe(true);
    expect([...container.querySelectorAll<HTMLButtonElement>('[data-prompt]')].every(b => b.disabled)).toBe(true);

    fireEvent.keyDown(input, { key: 'Enter' });
    fireEvent.submit(container.querySelector('#chatForm')!);
    fireEvent.click(container.querySelectorAll('[data-prompt]')[0]);
    expect(chatCalls).toBe(1);

    resolveChat?.();
    await waitFor(() => expect(container.querySelector<HTMLButtonElement>('#chatSend')?.disabled).toBe(false));
  });

  it('renders knowledge-grounded source pills cleanly and hides them when sources are empty', async () => {
    installMockFetch(
      healthy({
        '/api/chat': init => {
          const payload = JSON.parse(String(init.body));
          if (payload.message.includes('general')) {
            return ok({
              reply: 'General career encouragement without KB match.',
              success: true,
              model: 'gemini-3.8-flash',
              sources: [],
              grounding_mode: 'general_guidance',
            });
          }
          return ok({
            reply: 'Focus on SQL joins, CTEs, and pandas EDA projects.',
            success: true,
            model: 'gemini-3.8-flash',
            grounding_mode: 'knowledge_grounded',
            sources: [
              {
                source_id: 'kb-skills-roadmap',
                title: 'Technical Skills Roadmap',
                category: 'skills',
                section: 'Phase 1',
                source_path: 'skills/analytics_and_ml_roadmap.md',
                score: 0.34,
              },
            ],
          });
        },
      })
    );

    const { container } = render(<App />);
    await waitFor(() => expect(normText(container.querySelector('#statusText'))).toBe('Model online'));

    const input = container.querySelector<HTMLTextAreaElement>('#chatInput')!;
    fireEvent.change(input, { target: { value: 'How should I prepare SQL?' } });
    fireEvent.submit(container.querySelector('#chatForm')!);

    await waitFor(() => expect(container.querySelectorAll('.chat-source-pill')).toHaveLength(1));
    expect(normText(container.querySelector('.chat-sources__label'))).toBe('Curated guides:');
    expect(normText(container.querySelector('.chat-source-pill'))).toContain('Technical Skills Roadmap');

    fireEvent.change(input, { target: { value: 'general study hello' } });
    fireEvent.submit(container.querySelector('#chatForm')!);
    await waitFor(() => expect(container.querySelectorAll('#chatLog .chat-bubble--ai')).toHaveLength(3));
    expect(container.querySelectorAll('.chat-sources')).toHaveLength(1);
  });

  it('handles streaming interruption without appending duplicate content, searches conversations, and toggles panels', async () => {
    let streamAttempt = 0;
    const baseRoutes: Record<string, MockRoute> = {
      '/health': ok(readyFx),
      '/model-info': ok(modelInfoFx),
      '/predict': ok(predictFullFx),
      '/api/mentor/status': ok({
        api_key_configured: true,
        assistant_ready: true,
        primary_provider: 'gemini',
        fallback_provider: 'groq',
        primary_model: 'gemini-3.8-flash',
        fallback_model: 'gemini-3.5-flash-lite',
        providers: {
          gemini: { configured: true, model: 'gemini-3.8-flash', state: 'cooldown', cooldown_remaining_seconds: 18 },
          groq: { configured: true, model: 'llama-3.3-70b-versatile', state: 'ready', cooldown_remaining_seconds: 0 },
        },
        knowledge_index_loaded: true,
        knowledge_document_count: 6,
        knowledge_chunk_count: 35,
        streaming_supported: true,
      }),
    };
    const rawFetch = installMockFetch(baseRoutes);
    void rawFetch;
    const baseFetchImpl = globalThis.fetch;

    vi.stubGlobal('fetch', async (url: string | URL, init: RequestInit = {}) => {
      const pathKey = String(url).split('?')[0];
      if (pathKey === '/api/chat/stream') {
        streamAttempt += 1;
        const sseChunks =
          streamAttempt === 1
            ? [
                'event: meta\ndata: {"request_id":"r1","provider":"gemini","model":"gemini-3.8-flash","fallback_used":false,"grounding_mode":"general_guidance","sources":[]}\n\n',
                'event: token\ndata: {"text":"Partial Gemini answer "}\n\n',
                'event: error\ndata: {"status_code":503,"code":"stream_interrupted","provider":"gemini","interrupted":true,"retryable":true,"message":"Stream interrupted before completion."}\n\n',
              ]
            : [
                'event: meta\ndata: {"request_id":"r2","provider":"groq","model":"llama-3.3-70b-versatile","fallback_used":true,"grounding_mode":"knowledge_grounded","sources":[{"source_id":"kb-sql","title":"SQL Guide","category":"skills","source_path":"skills/sql.md","score":0.42}]}\n\n',
                'event: token\ndata: {"text":"Fresh answer from Groq **after clean retry**."}\n\n',
                'event: done\ndata: {"reply":"Fresh answer from Groq **after clean retry**.","success":true,"provider":"groq","model":"llama-3.3-70b-versatile","fallback_used":true,"grounding_mode":"knowledge_grounded","sources":[{"source_id":"kb-sql","title":"SQL Guide","category":"skills","source_path":"skills/sql.md","score":0.42}],"session_id":null}\n\n',
              ];
        const encoded = sseChunks.map(s => new TextEncoder().encode(s));
        let idx = 0;
        return {
          ok: true,
          status: 200,
          headers: { get: (h: string) => (h.toLowerCase() === 'content-type' ? 'text/event-stream' : null) },
          body: {
            getReader: () => ({
              read: async () => (idx < encoded.length ? { value: encoded[idx++], done: false } : { value: undefined, done: true }),
            }),
          },
        } as unknown as Response;
      }
      return baseFetchImpl(url, init);
    });

    const { container } = render(<App />);
    await waitFor(() => expect(normText(container.querySelector('#statusText'))).toBe('Model online'));

    fireEvent.click(container.querySelector('[data-view-tab="mentor"]')!);
    await waitFor(() => expect(container.querySelector('#groundingStatusBadge')).not.toBeNull());
    // Provider privacy guarantee: Gemini/Groq names are never rendered in student-facing UI
    expect(container.querySelector('#geminiBadge')).toBeNull();
    expect(normText(container)).not.toMatch(/Powered by Google Gemini|Groq fallback active/i);

    const input = container.querySelector<HTMLTextAreaElement>('#chatInput')!;
    fireEvent.change(input, { target: { value: 'Explain SQL indexing cleanly' } });
    fireEvent.submit(container.querySelector('#chatForm')!);

    // Interrupted partial response is rendered with warning banner + Retry from start
    await waitFor(() => expect(container.querySelector('.chat-bubble--interrupted')).not.toBeNull());
    expect(normText(container.querySelector('.chat-bubble--interrupted'))).toContain('Partial Gemini answer');
    expect(container.querySelector('.chat-interrupted-banner__retry')).not.toBeNull();

    // Retry starts a clean fresh response rather than appending onto the partial bubble
    fireEvent.click(container.querySelector('.chat-interrupted-banner__retry')!);
    await waitFor(() => expect(container.querySelector('.chat-bubble--interrupted')).toBeNull());
    await waitFor(() => expect(normText(container.querySelector('#chatLog'))).toContain('Fresh answer from Groq after clean retry.'));
    expect(normText(container.querySelector('#chatLog'))).not.toContain('Partial Gemini answer');
    expect(container.querySelector('.chat-provider-chip')).toBeNull();

    // Conversation search filters recent sessions cleanly
    const searchInput = container.querySelector<HTMLInputElement>('#chatSessionSearch')!;
    fireEvent.change(searchInput, { target: { value: 'no-such-thread-xyz' } });
    expect(container.querySelectorAll('.session-item')).toHaveLength(0);
    expect(normText(container.querySelector('.rail__empty'))).toContain('No matching conversations found');
    fireEvent.change(searchInput, { target: { value: '' } });
    expect(container.querySelectorAll('.session-item').length).toBeGreaterThanOrEqual(1);

    // Context panel toggles and renders curated source without exposing provider routing internals
    fireEvent.click(container.querySelector('button[title*="context panel"]')!);
    expect(normText(container.querySelector('.mentor__context'))).toContain('SQL Guide');
    expect(normText(container.querySelector('.mentor__context'))).toContain('Workspace status');
    expect(normText(container.querySelector('.mentor__context'))).not.toContain('Fallback · Groq');
  });

  it('supports manual Search the web toggle, live search status, inline [1] citations, web source cards, and disclosure', async () => {
    const capturedBodies: Array<Record<string, unknown>> = [];
    const rawFetch = installMockFetch({
      '/health': ok(readyFx),
      '/model-info': ok(modelInfoFx),
      '/predict': ok(predictFullFx),
      '/api/mentor/status': ok({
        api_key_configured: true,
        assistant_ready: true,
        knowledge_index_loaded: true,
        knowledge_document_count: 6,
        knowledge_chunk_count: 35,
        streaming_supported: true,
        web_search_available: true,
      }),
    });
    void rawFetch;
    const baseFetchImpl = globalThis.fetch;

    vi.stubGlobal('fetch', async (url: string | URL, init: RequestInit = {}) => {
      const pathKey = String(url).split('?')[0];
      if (pathKey === '/api/chat/stream') {
        const body = JSON.parse(String(init.body || '{}')) as Record<string, unknown>;
        capturedBodies.push(body);
        const sseChunks =
          body.web_search === 'off'
            ? [
                'event: meta\ndata: {"request_id":"w2","grounding_mode":"general_guidance","execution_mode":"llm_only","search_status":"timeout","search_disclosure":"Live web search timed out; answering using available knowledge without live sources.","sources":[],"web_sources":[]}\n\n',
                'event: token\ndata: {"text":"General advice without live search."}\n\n',
                'event: done\ndata: {"reply":"General advice without live search.","success":true,"grounding_mode":"general_guidance","execution_mode":"llm_only","search_status":"timeout","search_disclosure":"Live web search timed out; answering using available knowledge without live sources.","sources":[],"web_sources":[],"session_id":null}\n\n',
              ]
            : [
                'event: search\ndata: {"status":"searching","queries":["GATE 2026 official registration dates"]}\n\n',
                'event: search\ndata: {"status":"ok","found_count":1}\n\n',
                'event: meta\ndata: {"request_id":"w1","grounding_mode":"knowledge_grounded","execution_mode":"hybrid_rag_web","search_status":"ok","sources":[{"source_id":"kb-exam","title":"Exam Guide","category":"exams","source_path":"exams/guide.md","score":0.61}],"web_sources":[{"source_id":"web-1","citation_index":1,"source_type":"web","title":"GATE 2026 Registration Schedule","category":"web_search","source_path":"https://gate2026.iit.ac.in/dates","url":"https://gate2026.iit.ac.in/dates","domain":"gate2026.iit.ac.in","published_date":"2026-10-12","excerpt":"Applications open online for 2026 candidates."}]}\n\n',
                'event: token\ndata: {"text":"Applications are open online for 2026 candidates [1]. Check our prep guide too."}\n\n',
                'event: done\ndata: {"reply":"Applications are open online for 2026 candidates [1]. Check our prep guide too.","success":true,"grounding_mode":"knowledge_grounded","execution_mode":"hybrid_rag_web","search_status":"ok","sources":[{"source_id":"kb-exam","title":"Exam Guide","category":"exams","source_path":"exams/guide.md","score":0.61}],"web_sources":[{"source_id":"web-1","citation_index":1,"source_type":"web","title":"GATE 2026 Registration Schedule","category":"web_search","source_path":"https://gate2026.iit.ac.in/dates","url":"https://gate2026.iit.ac.in/dates","domain":"gate2026.iit.ac.in","published_date":"2026-10-12","excerpt":"Applications open online for 2026 candidates."}]}\n\n',
              ];
        const encoded = sseChunks.map(s => new TextEncoder().encode(s));
        let idx = 0;
        return {
          ok: true,
          status: 200,
          headers: { get: (h: string) => (h.toLowerCase() === 'content-type' ? 'text/event-stream' : null) },
          body: {
            getReader: () => ({
              read: async () => (idx < encoded.length ? { value: encoded[idx++], done: false } : { value: undefined, done: true }),
            }),
          },
        } as unknown as Response;
      }
      return baseFetchImpl(url, init);
    });

    const { container } = render(<App />);
    await waitFor(() => expect(normText(container.querySelector('#statusText'))).toBe('Model online'));
    fireEvent.click(container.querySelector('[data-view-tab="mentor"]')!);

    const webOnBtn = container.querySelector<HTMLButtonElement>('[data-web-mode="on"]')!;
    fireEvent.click(webOnBtn);
    expect(webOnBtn.getAttribute('aria-pressed')).toBe('true');

    const input = container.querySelector<HTMLTextAreaElement>('#chatInput')!;
    fireEvent.change(input, { target: { value: 'What are the GATE 2026 registration dates?' } });
    fireEvent.submit(container.querySelector('#chatForm')!);

    await waitFor(() => expect(container.querySelectorAll('.web-source-card')).toHaveLength(1));
    expect(capturedBodies[0].web_search).toBe('on');

    const cardLink = container.querySelector<HTMLAnchorElement>('.web-source-card')!;
    expect(cardLink.href).toBe('https://gate2026.iit.ac.in/dates');
    expect(cardLink.target).toBe('_blank');
    expect(normText(cardLink)).toContain('GATE 2026 Registration Schedule');
    expect(normText(cardLink)).toContain('gate2026.iit.ac.in');

    const inlineCitation = container.querySelector<HTMLAnchorElement>('.md-citation-badge')!;
    expect(inlineCitation).not.toBeNull();
    expect(inlineCitation.href).toBe('https://gate2026.iit.ac.in/dates');
    expect(normText(inlineCitation)).toBe('[1]');

    // Curated guide pill renders separately from Web sources
    expect(container.querySelectorAll('.chat-source-pill')).toHaveLength(1);
    // Vendor name privacy guarantee
    expect(normText(container)).not.toMatch(/tavily/i);

    // Turning web search Off omits live search and renders honest disclosure when backend signals timeout
    fireEvent.click(container.querySelector('[data-web-mode="off"]')!);
    fireEvent.change(input, { target: { value: 'Try without search' } });
    fireEvent.submit(container.querySelector('#chatForm')!);
    await waitFor(() => expect(container.querySelector('.chat-search-disclosure')).not.toBeNull());
    expect(capturedBodies[1].web_search).toBe('off');
    expect(normText(container.querySelector('.chat-search-disclosure'))).toContain('timed out');

    // Regenerate action is exposed and re-runs the latest prompt cleanly
    const regenBtn = container.querySelector<HTMLButtonElement>('#chatRegenerate')!;
    expect(regenBtn).not.toBeNull();
    fireEvent.click(regenBtn);
    await waitFor(() => expect(capturedBodies).toHaveLength(3));
    expect(capturedBodies[2].message).toBe('Try without search');
    await waitFor(() => expect(container.querySelector<HTMLButtonElement>('#chatSend')?.disabled).toBe(false));
    expect(container.querySelectorAll('.chat-bubble--user')).toHaveLength(2);
    expect(container.querySelectorAll('.chat-bubble--ai:not(.chat-bubble--welcome)')).toHaveLength(2);
    expect(normText(container.querySelectorAll('.chat-bubble--user')[1])).toContain('Try without search');
    vi.stubGlobal('fetch', async () => new Response('', { status: 503 }));
    fireEvent.click(container.querySelector('#chatRegenerate')!);
    await waitFor(() => expect(container.querySelector<HTMLElement>('#chatError')?.hidden).toBe(false));
    expect(normText(container.querySelector('#chatLog'))).toContain('General advice without live search.');
    expect(container.querySelectorAll('.chat-bubble--user')).toHaveLength(2);
  });
});
