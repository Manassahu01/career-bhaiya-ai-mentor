import { describe, it, expect, vi, afterEach, beforeEach } from 'vitest';
import { render, fireEvent, waitFor } from '@testing-library/react';
import App from '../src/app/App';
import readyFx from './fixtures/ready.json';
import modelInfoFx from './fixtures/model_info.json';
import predictFullFx from './fixtures/predict_full.json';

type MockRoute =
  | { status: number; body?: unknown; sse?: string[] }
  | ((init: RequestInit) => Promise<{ status: number; body?: unknown; sse?: string[] }> | { status: number; body?: unknown; sse?: string[] });

const ok = (body: unknown) => ({ status: 200, body });

function createLocalStorageMock() {
  let store: Record<string, string> = {};
  return {
    getItem: (key: string) => (key in store ? store[key] : null),
    setItem: (key: string, value: string) => {
      store[key] = String(value);
    },
    removeItem: (key: string) => {
      delete store[key];
    },
    clear: () => {
      store = {};
    },
  };
}

function installWorkspaceMock(routes: Record<string, MockRoute> = {}) {
  const calls: { url: string; body: Record<string, unknown> | null }[] = [];
  const allRoutes: Record<string, MockRoute> = {
    '/health': ok(readyFx),
    '/model-info': ok(modelInfoFx),
    '/predict': ok(predictFullFx),
    '/api/mentor/status': ok({
      api_key_configured: true,
      primary_model: 'gemini-3.8-flash',
      fallback_model: 'gemini-3.5-flash-lite',
      knowledge_index_loaded: true,
      knowledge_document_count: 6,
      knowledge_chunk_count: 35,
      streaming_supported: true,
    }),
    '/api/knowledge': ok({
      index_available: true,
      document_count: 1,
      chunk_count: 6,
      documents: [
        {
          source_id: 'kb-skills-roadmap',
          title: 'Technical Skills Roadmap for Analytics, SWE and ML',
          category: 'skills',
          audience: 'College students',
          source_path: 'skills/analytics_and_ml_roadmap.md',
          sections: ['Phase 1: SQL Fluency', 'Phase 2: Python'],
          summary: 'Structured milestones from SQL to production ML APIs.',
          chunk_count: 6,
        },
      ],
    }),
    ...routes,
  };

  vi.stubGlobal('fetch', async (url: string | URL, init: RequestInit = {}) => {
    const pathKey = String(url).split('?')[0];
    const route = allRoutes[pathKey];
    calls.push({ url: String(url), body: init.body ? JSON.parse(String(init.body)) : null });
    if (!route) throw new TypeError(`no route in test: ${url}`);
    const resolved = typeof route === 'function' ? await route(init) : route;

    if (resolved.sse) {
      const chunks = resolved.sse.map(chunk => new TextEncoder().encode(chunk));
      let idx = 0;
      return {
        ok: true,
        status: 200,
        headers: { get: (h: string) => (h.toLowerCase() === 'content-type' ? 'text/event-stream' : null) },
        body: {
          getReader: () => ({
            read: async () => {
              if (idx < chunks.length) {
                return { value: chunks[idx++], done: false };
              }
              return { value: undefined, done: true };
            },
          }),
        },
      } as unknown as Response;
    }

    return {
      ok: resolved.status >= 200 && resolved.status < 300,
      status: resolved.status,
      headers: { get: () => 'application/json' },
      json: async () => JSON.parse(JSON.stringify(resolved.body)),
    } as unknown as Response;
  });

  return calls;
}

const normText = (el: Element | null) => (el?.textContent ?? '').replace(/\s+/g, ' ').trim();

beforeEach(() => {
  vi.stubGlobal('localStorage', createLocalStorageMock());
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('Career Bhaiya SaaS Workspace Flows', () => {
  it('navigates all SaaS views, persists light/dark/system theme, and updates roadmap progress', async () => {
    installWorkspaceMock();
    const { container } = render(<App />);

    await waitFor(() => expect(normText(container.querySelector('#statusText'))).toBe('Model online'));
    expect(document.body.dataset.activeView).toBe('overview');
    expect(normText(container.querySelector('#hero-h'))).toBe('Your next chapter starts here.');

    // Command palette opens and navigates cleanly via search button
    fireEvent.click(container.querySelector('.topbar__cmd-btn')!);
    expect(container.querySelector('.cmd-dialog')).not.toBeNull();
    fireEvent.click(container.querySelector('.cmd-dialog__esc')!);

    // Navigate to Explore Careers view, filter tracks, and compare two roles side-by-side
    fireEvent.click(container.querySelector('[data-view-tab="explore"]')!);
    expect(document.body.dataset.activeView).toBe('explore');
    const compareButtons = [...container.querySelectorAll<HTMLButtonElement>('.explore-card button[aria-pressed]')];
    expect(compareButtons.length).toBeGreaterThanOrEqual(6);
    fireEvent.click(compareButtons[0]);
    fireEvent.click(compareButtons[2]);
    expect(container.querySelector('.compare-table')).not.toBeNull();

    // Navigate to Saved Workspace view
    fireEvent.click(container.querySelector('[data-view-tab="saved"]')!);
    expect(document.body.dataset.activeView).toBe('saved');

    // Open Settings and test light / dark / system theme persistence
    fireEvent.click(container.querySelector('[data-view-tab="settings"]')!);
    expect(document.body.dataset.activeView).toBe('settings');
    fireEvent.click(container.querySelector('[data-theme-pref="dark"]')!);
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark');
    expect(window.localStorage.getItem('career_bhaiya_theme_pref')).toBe('dark');

    // Configure Career Profile with preferred learning style & opt-in disabled by default
    fireEvent.change(container.querySelector('#profEducation')!, { target: { value: 'BTech CSE Final Year' } });
    fireEvent.change(container.querySelector('#profRole')!, { target: { value: 'Data Analyst' } });
    fireEvent.change(container.querySelector('#profLearningStyle')!, { target: { value: 'Hands-on projects' } });
    fireEvent.click(container.querySelector('#saveProfileBtn')!);
    const accountButtons = Array.from(container.querySelectorAll<HTMLButtonElement>('.guest-account button'));
    expect(accountButtons.map(b => b.textContent)).toEqual(['Login', 'Register']);
    accountButtons.forEach(b => expect(b).toBeDisabled());
    expect(window.localStorage.getItem('career_bhaiya_profile_v1')).toContain('Hands-on projects');

    // Navigate to Career Roadmap, toggle milestone & add custom task
    fireEvent.click(container.querySelector('[data-view-tab="roadmap"]')!);
    expect(normText(container.querySelector('.roadmap-progress__pct'))).toBe('0%');
    const firstCheckbox = container.querySelector<HTMLInputElement>('.roadmap-item input[type="checkbox"]')!;
    fireEvent.click(firstCheckbox);
    expect(normText(container.querySelector('.roadmap-progress__pct'))).toBe('25%');

    fireEvent.change(container.querySelector('#roadmapNewTitle')!, {
      target: { value: 'Complete 20 SQL window queries' },
    });
    fireEvent.click(container.querySelector('#addRoadmapTaskBtn')!);
    expect(normText(container.querySelector('.roadmap-list'))).toContain('Complete 20 SQL window queries');
  });

  it('loads curated guides, saves mentor replies, manages sessions, and enforces opt-in profile consent', async () => {
    const calls = installWorkspaceMock({
      '/api/chat/stream': () => ({
        status: 200,
        sse: [
          'event: meta\ndata: {"request_id":"req1","model":"gemini-3.8-flash","grounding_mode":"knowledge_grounded","sources":[{"source_id":"kb-skills-roadmap","title":"Technical Skills Roadmap","category":"skills","source_path":"skills/analytics_and_ml_roadmap.md","score":0.35}]}\n\n',
          'event: token\ndata: {"text":"Master SQL joins "}\n\n',
          'event: token\ndata: {"text":"and window functions."}\n\n',
          'event: done\ndata: {"reply":"Master SQL joins and window functions.","success":true,"model":"gemini-3.8-flash","grounding_mode":"knowledge_grounded","sources":[{"source_id":"kb-skills-roadmap","title":"Technical Skills Roadmap","category":"skills","source_path":"skills/analytics_and_ml_roadmap.md","score":0.35}],"session_id":null}\n\n',
        ],
      }),
    });

    const { container } = render(<App />);
    await waitFor(() => expect(normText(container.querySelector('#statusText'))).toBe('Model online'));

    // Browse Curated Resources catalog fetched from GET /api/knowledge
    fireEvent.click(container.querySelector('[data-view-tab="resources"]')!);
    await waitFor(() => expect(normText(container.querySelector('.guide-card__title'))).toContain('Technical Skills Roadmap'));

    // Go to AI Career Assistant and send a streamed message (opt-in OFF -> no profile_context)
    fireEvent.click(container.querySelector('[data-view-tab="mentor"]')!);
    const input = container.querySelector<HTMLTextAreaElement>('#chatInput')!;
    fireEvent.change(input, { target: { value: 'How do I study SQL?' } });
    fireEvent.submit(container.querySelector('#chatForm')!);

    await waitFor(() =>
      expect(normText(container.querySelectorAll('#chatLog .chat-bubble--ai')[1])).toContain(
        'Master SQL joins and window functions.'
      )
    );
    const firstStreamBody = calls.find(c => c.url === '/api/chat/stream')?.body ?? {};
    expect(firstStreamBody).not.toHaveProperty('profile_context');
    expect(firstStreamBody).not.toHaveProperty('exam_score');

    // Save reply to Saved Workspace & check Resources -> Saved Workspace tab
    fireEvent.click(container.querySelectorAll('#chatLog .chat-bubble--ai')[1].querySelector('button')!);
    fireEvent.click(container.querySelector('[data-view-tab="resources"]')!);
    const savedTabBtn = [...container.querySelectorAll('.segmented__btn')].find(b =>
      normText(b).includes('Saved Workspace')
    )!;
    fireEvent.click(savedTabBtn);
    expect(normText(container.querySelector('.saved-card__body'))).toContain('Master SQL joins and window functions.');

    // Enable Career Profile opt-in in Settings and verify profile_context is transmitted without predictor scores
    fireEvent.click(container.querySelector('[data-view-tab="settings"]')!);
    fireEvent.change(container.querySelector('#profRole')!, { target: { value: 'ML Engineer' } });
    fireEvent.click(container.querySelector('#profConsent')!);
    fireEvent.click(container.querySelector('#saveProfileBtn')!);

    fireEvent.click(container.querySelector('[data-view-tab="mentor"]')!);
    fireEvent.change(input, { target: { value: 'What next?' } });
    fireEvent.submit(container.querySelector('#chatForm')!);
    await waitFor(() => expect(calls.filter(c => c.url === '/api/chat/stream')).toHaveLength(2));
    const optInBody = calls.filter(c => c.url === '/api/chat/stream')[1]?.body as {
      profile_context?: { target_role?: string };
    };
    expect(optInBody.profile_context?.target_role).toBe('ML Engineer');
    expect(optInBody).not.toHaveProperty('exam_score');
  });

  it('generates AI Career Plan, lets user approve only selected edited tasks, and updates dashboard metrics', async () => {
    installWorkspaceMock({
      '/api/career-plan': () =>
        ok({
          target_role: 'Data Analyst',
          summary: 'Prioritize SQL mastery and portfolio storytelling.',
          grounding_mode: 'knowledge_grounded',
          model: 'gemini-3.8-flash',
          success: true,
          sources: [
            {
              source_id: 'kb-skills-roadmap',
              title: 'Technical Skills Roadmap',
              category: 'skills',
              source_path: 'skills/analytics_and_ml_roadmap.md',
              score: 0.4,
            },
          ],
          tasks: [
            {
              category: 'skills',
              milestone: 'Phase 1 · SQL',
              title: 'Practice 25 SQL CTE and window function queries',
              rationale: 'Core analyst round skill',
            },
            {
              category: 'projects',
              milestone: 'Phase 2 · Portfolio',
              title: 'Skip this unapproved experimental task',
              rationale: 'Optional project',
            },
          ],
        }),
    });

    const { container } = render(<App />);
    await waitFor(() => expect(normText(container.querySelector('#statusText'))).toBe('Model online'));

    fireEvent.click(container.querySelector('[data-view-tab="roadmap"]')!);
    fireEvent.change(container.querySelector('#planSkillsInput')!, { target: { value: 'Excel, basic SQL' } });
    fireEvent.click(container.querySelector('#generateCareerPlanBtn')!);

    await waitFor(() => expect(container.querySelector('#planReviewBox')).not.toBeNull());
    expect(normText(container.querySelector('#planReviewBox'))).toContain('Technical Skills Roadmap');

    // Uncheck the 2nd suggested task and edit the 1st task title before approving
    const checkboxes = [...container.querySelectorAll<HTMLInputElement>('.plan-task-row input[type="checkbox"]')];
    expect(checkboxes).toHaveLength(2);
    fireEvent.click(checkboxes[1]);

    const titleInputs = [...container.querySelectorAll<HTMLInputElement>('.plan-task-row__title-input')];
    fireEvent.change(titleInputs[0], { target: { value: 'Approved SQL CTE & Window Sprint' } });

    fireEvent.click(container.querySelector('#approvePlanTasksBtn')!);
    expect(container.querySelector('#planReviewBox')).toBeNull();

    const roadmapText = normText(container.querySelector('.roadmap-list'));
    expect(roadmapText).toContain('Approved SQL CTE & Window Sprint');
    expect(roadmapText).not.toContain('Skip this unapproved experimental task');

    // Check off 1st roadmap task and verify genuine progress appears on Overview Dashboard
    const firstTask = container.querySelector<HTMLInputElement>('.roadmap-list input[type="checkbox"]')!;
    fireEvent.click(firstTask);
    fireEvent.click(container.querySelector('[data-view-tab="overview"]')!);
    expect(normText(container.querySelector('.kpi-strip'))).toContain('20%');
  });
});
