import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, fireEvent, waitFor } from '@testing-library/react';
import App from '../src/app/App';
import readyFx from './fixtures/ready.json';
import modelInfoFx from './fixtures/model_info.json';
import predictFullFx from './fixtures/predict_full.json';
import predictEarlyFx from './fixtures/predict_early.json';
import predictNoticesFx from './fixtures/predict_notices.json';
import invalid422Fx from './fixtures/invalid_422.json';
import unavailable503Fx from './fixtures/unavailable_503.json';

const FIXTURES = {
  ready: readyFx,
  model_info: modelInfoFx,
  predict_full: predictFullFx,
  predict_early: predictEarlyFx,
  predict_notices: predictNoticesFx,
  invalid_422: invalid422Fx,
  unavailable_503: unavailable503Fx,
} as const;

const fx = <K extends keyof typeof FIXTURES>(name: K) => FIXTURES[name];

const GITHUB = 'https://github.com/Manassahu01/Student_placement_Prediction_app';

type MockRoute =
  | { status: number; body?: unknown; raw?: string; reject?: Error }
  | ((init: RequestInit) => Promise<{ status: number; body?: unknown; raw?: string }> | { status: number; body?: unknown; raw?: string });

const ok = (body: unknown) => ({ status: 200, body });
const healthy = (extra: Record<string, MockRoute> = {}): Record<string, MockRoute> => ({
  '/health': ok(fx('ready')),
  '/model-info': ok(fx('model_info')),
  ...extra,
});

function installMockFetch(routes: Record<string, MockRoute>) {
  const calls: { url: string; body: Record<string, unknown> | null }[] = [];
  vi.stubGlobal('fetch', async (url: string | URL, init: RequestInit = {}) => {
    const pathKey = String(url).split('?')[0];
    const route = routes[pathKey];
    calls.push({ url: String(url), body: init.body ? JSON.parse(String(init.body)) : null });
    if (!route) throw new TypeError(`no route in test: ${url}`);
    if (typeof route === 'object' && route.reject) throw route.reject;
    const resolved = typeof route === 'function' ? await route(init) : route;
    return {
      ok: resolved.status >= 200 && resolved.status < 300,
      status: resolved.status,
      json: async () => {
        if ('raw' in resolved && resolved.raw !== undefined) return JSON.parse(resolved.raw);
        return JSON.parse(JSON.stringify(resolved.body));
      },
    } as Response;
  });
  return calls;
}

const normText = (el: Element | null) => (el?.textContent ?? '').replace(/\s+/g, ' ').trim();

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('Placement Simulator UI Flows', () => {
  it('renders healthy service status, model description, reference values, and first prediction', async () => {
    const calls = installMockFetch(healthy({ '/predict': ok(fx('predict_full')) }));
    const { container } = render(<App />);

    await waitFor(() => expect(normText(container.querySelector('#statusText'))).toBe('Model online'));
    await waitFor(() => expect(container.querySelector('#bigNum')?.textContent).not.toBe('—'));

    const info = fx('model_info').variants.full;
    const desc = normText(container.querySelector('#modelDesc'));
    expect(desc).toContain(info.selected_model);
    expect(desc).toMatch(/95% interval/);
    expect(desc).toMatch(/synthetic/);
    for (const c of info.compared) {
      expect(desc).toContain(c.model);
    }

    const refField = container.querySelector('#field_study_hours');
    expect(refField).not.toHaveClass('no-ref');
    expect(normText(refField?.querySelector('.avg-label') ?? null)).toBe(
      `ref ${+info.reference_student.study_hours.toFixed(1)}`
    );
    expect(container.querySelector<HTMLElement>('#inputNotices')?.hidden).toBe(true);
    expect(normText(container.querySelector('#thresholdNote'))).toMatch(
      /Label rule: "Placed" when the estimated probability is at least 50%/
    );
    expect(normText(container.querySelector('#dataNote'))).toMatch(/synthetic/i);
    expect(calls.some(c => c.url === '/predict')).toBe(true);
  });

  it('displays API input notices as informational text distinct from errors', async () => {
    installMockFetch(healthy({ '/predict': ok(fx('predict_notices')) }));
    const { container } = render(<App />);

    await waitFor(() => expect(container.querySelector<HTMLElement>('#inputNotices')?.hidden).toBe(false));
    const expected = fx('predict_notices').warnings;
    const items = [...container.querySelectorAll('#noticeList li')];
    expect(items).toHaveLength(expected.length);
    expected.forEach((w: { message: string }, i: number) => {
      expect(normText(items[i])).toContain(w.message);
    });
    expect(items.map(li => normText(li.querySelector('b')))).toEqual([
      'Branch not recognised',
      'Daily hours add up to more than 24',
      'Unusual combination of values',
    ]);
    expect(container.querySelector<HTMLElement>('#stageError')?.hidden).toBe(true);
    const box = container.querySelector('#inputNotices');
    expect(box?.getAttribute('role')).toBe('status');
    expect(box?.getAttribute('aria-live')).toBe('polite');
    expect(normText(box)).toMatch(/not a validated out-of-distribution detector/);
    expect(normText(box)).toMatch(/not a confidence or reliability score/);
  });

  it('never parses response values as HTML (XSS defense)', async () => {
    const hostile = JSON.parse(JSON.stringify(fx('predict_full')));
    const bomb = '<img src=x onerror="window.__xss=1"><script>window.__xss=2</script>';
    hostile.warnings = [{ code: '<b>x</b>', severity: 'notice', message: bomb }];
    hostile.top_factors[0].label = bomb;
    hostile.top_factors[0].display = bomb;
    hostile.explanation.reference_student[0].label = bomb;
    hostile.explanation.reference_student[0].display = bomb;
    hostile.data_notice = bomb;
    hostile.model_name = bomb;

    installMockFetch(healthy({ '/predict': ok(hostile) }));
    const { container } = render(<App />);

    await waitFor(() => expect(container.querySelector<HTMLElement>('#inputNotices')?.hidden).toBe(false));
    expect((window as unknown as { __xss?: unknown }).__xss).toBeUndefined();
    for (const sel of ['#noticeList', '#whyList', '#refList', '#resCode', '#dataNote']) {
      expect(container.querySelectorAll(`${sel} img, ${sel} script`)).toHaveLength(0);
    }
    expect(normText(container.querySelector('#noticeList li span'))).toBe(bomb);
    expect(container.querySelector('#noticeList li b')?.textContent).toBe('Notice');
  });

  it('shows 422 validation errors as input issues while keeping service status online', async () => {
    installMockFetch(healthy({ '/predict': { status: 422, body: fx('invalid_422') } }));
    const { container } = render(<App />);

    await waitFor(() => expect(container.querySelector<HTMLElement>('#stageError')?.hidden).toBe(false));
    expect(normText(container.querySelector('#stageError'))).toMatch(/Some inputs were rejected by the service\. study hours/);
    expect(container.querySelector('#stageError')?.getAttribute('role')).toBe('alert');
    expect(normText(container.querySelector('#statusText'))).toBe('Model online');
    expect(container.querySelector<HTMLElement>('#inputNotices')?.hidden).toBe(true);
    expect(container.querySelector<HTMLElement>('#notice')?.hidden).toBe(true);
  });

  it('shows models unavailable banner and diagnostic on 503 from /health and /predict', async () => {
    const down = fx('unavailable_503');
    installMockFetch({
      '/health': { status: 503, body: down },
      '/model-info': { status: 503, body: { error: down.error } },
      '/predict': { status: 503, body: { error: down.error } },
    });
    const { container } = render(<App />);

    await waitFor(() => expect(normText(container.querySelector('#statusText'))).toBe('Models unavailable'));
    expect(container.querySelector<HTMLElement>('#notice')?.hidden).toBe(false);
    expect(normText(container.querySelector('#noticeTitle'))).toMatch(/models are not available/);
    expect(normText(container.querySelector('#noticeText'))).toMatch(/temporarily unavailable/);
    expect(container.querySelector('#modelDesc')?.textContent).toContain('Loading');
    expect(container.querySelector('#field_study_hours')).toHaveClass('no-ref');
  });

  it('switches to unavailable when /predict returns 503 after healthy startup', async () => {
    const down = fx('unavailable_503');
    installMockFetch(healthy({ '/predict': { status: 503, body: { error: down.error } } }));
    const { container } = render(<App />);

    await waitFor(() => expect(normText(container.querySelector('#statusText'))).toBe('Models unavailable'));
    expect(normText(container.querySelector('#stageError'))).toMatch(/not available right now/);
    expect(container.querySelector<HTMLElement>('#inputNotices')?.hidden).toBe(true);
    expect(container.querySelector<HTMLElement>('#status')?.dataset.state).toBe('unavailable');
  });

  it('shows offline banner on network failures', async () => {
    installMockFetch({
      '/health': { status: 0, reject: new TypeError('Failed to fetch') },
      '/model-info': { status: 0, reject: new TypeError('Failed to fetch') },
    });
    const { container } = render(<App />);

    await waitFor(() => expect(normText(container.querySelector('#statusText'))).toBe('Service offline'));
    expect(container.querySelector<HTMLElement>('#notice')?.hidden).toBe(false);
    expect(normText(container.querySelector('#noticeTitle'))).toMatch(/Can't reach/);
  });

  it('handles malformed prediction payloads without crashing', async () => {
    const cases: [string, MockRoute][] = [
      ['empty object', ok({})],
      ['not JSON', { status: 200, raw: 'not json' }],
      ['wrong status value', ok({ ...fx('predict_full'), placement_status: 'Maybe' })],
      ['probability is a string', ok({ ...fx('predict_full'), placement_probability: 'high' })],
    ];
    for (const [, route] of cases) {
      installMockFetch(healthy({ '/predict': route }));
      const { container, unmount } = render(<App />);
      await waitFor(() => expect(container.querySelector<HTMLElement>('#stageError')?.hidden).toBe(false));
      expect(normText(container.querySelector('#stageError'))).toMatch(/unexpected response/);
      expect(container.querySelector<HTMLElement>('#why')?.hidden).toBe(true);
      expect(container.querySelector<HTMLElement>('#inputNotices')?.hidden).toBe(true);
      unmount();
    }
  });

  it('degrades gracefully when optional prediction fields are malformed', async () => {
    const base = fx('predict_full');
    const cases = [
      { ...base, warnings: 'oops' },
      { ...base, warnings: [{ code: 'unknown_branch' }, null, 7] },
      { ...base, top_factors: [{ label: 1 }, null, { label: 'x', display: 'y', impact_points: 'NaN?' }] },
      { ...base, explanation: { reference_student: 'x' } },
      (({ decision_threshold: _dt, data_notice: _dn, ...rest }) => rest)(base),
    ];
    for (const body of cases) {
      installMockFetch(healthy({ '/predict': ok(body) }));
      const { container, unmount } = render(<App />);
      await waitFor(() => expect(container.querySelector('#bigNum')?.textContent).not.toBe('—'));
      expect(container.querySelector<HTMLElement>('#stageError')?.hidden).toBe(true);
      expect(container.querySelector<HTMLElement>('#inputNotices')?.hidden).toBe(true);
      unmount();
    }
  });

  it('never sends gender or student_id, and omits exam_score in early-warning mode', async () => {
    const calls = installMockFetch(
      healthy({
        '/predict': init => {
          const parsed = JSON.parse(String(init.body));
          return ok(parsed.exam_score === undefined ? fx('predict_early') : fx('predict_full'));
        },
      })
    );
    const { container } = render(<App />);

    await waitFor(() => expect(calls.some(c => c.url === '/predict')).toBe(true));
    const fullBody = calls.filter(c => c.url === '/predict').at(-1)?.body ?? {};
    expect(Object.keys(fullBody)).toEqual([
      'branch',
      'study_hours',
      'attendance',
      'sleep_hours',
      'internet_usage',
      'assignments_completed',
      'previous_score',
      'extracurricular',
      'exam_score',
    ]);

    const earlyCheckbox = container.querySelector<HTMLInputElement>('#early')!;
    fireEvent.click(earlyCheckbox);

    await waitFor(() =>
      expect(calls.filter(c => c.url === '/predict').some(c => !('exam_score' in (c.body ?? {})))).toBe(true)
    );
    for (const call of calls.filter(c => c.url === '/predict')) {
      expect(call.body).not.toHaveProperty('gender');
      expect(call.body).not.toHaveProperty('student_id');
    }
    await waitFor(() => expect(normText(container.querySelector('#modelTag'))).toMatch(/Early-warning model/));
    expect(normText(container.querySelector('#modelTag'))).toMatch(/not validated for use before exams/);
  });

  it('applies example student presets and reset button', async () => {
    const calls = installMockFetch(healthy({ '/predict': ok(fx('predict_full')) }));
    const { container } = render(<App />);

    await waitFor(() => expect(calls.filter(c => c.url === '/predict')).toHaveLength(1));
    fireEvent.click(container.querySelector('[data-example="risk"]')!);

    await waitFor(() => expect(calls.filter(c => c.url === '/predict')).toHaveLength(2));
    expect(container.querySelector<HTMLInputElement>('#n_exam_score')?.value).toBe('35');
    expect(container.querySelector<HTMLInputElement>('input[name="branch"]:checked')?.value).toBe('MECHANICAL');

    fireEvent.click(container.querySelector('#resetBtn')!);
    await waitFor(() => expect(calls.filter(c => c.url === '/predict')).toHaveLength(3));
    expect(container.querySelector<HTMLInputElement>('#n_exam_score')?.value).toBe('76');
    expect(container.querySelector<HTMLInputElement>('input[name="branch"]:checked')?.value).toBe('CSE');
  });

  it('preserves real repository links and accessibility essentials', async () => {
    installMockFetch(healthy({ '/predict': ok(fx('predict_full')) }));
    const { container } = render(<App />);

    await waitFor(() => expect(normText(container.querySelector('#statusText'))).toBe('Model online'));
    expect(container.querySelector<HTMLAnchorElement>('#ghLink')?.href).toBe(GITHUB);
    expect([...container.querySelectorAll<HTMLAnchorElement>('#credit a')].map(a => a.href)).toEqual([
      GITHUB,
      new URL("/docs",window.location.href).href,
    ]);
    expect([...container.querySelectorAll<HTMLAnchorElement>('a[target="_blank"]')].every(a => /noopener/.test(a.rel))).toBe(true);
    container.querySelectorAll<HTMLInputElement>('input[type="number"]').forEach(input => {
      expect(container.querySelector(`label[for="${input.id}"]`)).not.toBeNull();
    });
  });
});
