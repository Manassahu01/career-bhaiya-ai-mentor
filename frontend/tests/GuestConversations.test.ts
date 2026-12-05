import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { openGuestConversations, exportConversations } from '../src/utils/guestConversations';
import { streamMentorMessage } from '../src/services/mentorService';
import { buildContext } from '../src/utils/chatContext';
import { STORAGE_KEYS } from '../src/utils/storage';
import type { ConversationSession } from '../src/types';

function conversations(n: number): ConversationSession[] {
  return Array.from({ length: n }, (_, i) => ({
    id: String(i), title: 'SQL interview', createdAt: '', updatedAt: '',
    messages: [{ id: String(i), role: 'user', content: 'Five hours a week' }],
  }));
}
function locks() {
  Object.defineProperty(navigator, 'locks', { configurable: true, value: { request: async (_: string, fn: () => unknown) => fn() } });
}
beforeEach(() => {
  const values = new Map<string, string>();
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
    clear: () => values.clear(),
  });
});
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); Reflect.deleteProperty(navigator, 'locks'); });

it('restores legacy history, retains 25 conversations, and persists explicit clearing', async () => {
  locks();
  const all = conversations(25);
  localStorage.setItem(STORAGE_KEYS.SESSIONS, JSON.stringify(all.slice(0, 20)));
  const file = openGuestConversations();
  expect(file.sessions).toHaveLength(20);
  expect(await file.save(all)).toBe('');
  expect(openGuestConversations().sessions).toEqual(all);
  expect(await file.save([])).toBe('');
  expect(openGuestConversations().sessions).toEqual([]);
});

it('protects newer writes across tabs and retains the unsaved local transcript', async () => {
  locks();
  const first = openGuestConversations();
  const stale = openGuestConversations();
  await first.save(conversations(2));
  const draft = conversations(3);
  expect(await stale.save(draft)).toMatch(/another tab/);
  expect(openGuestConversations().sessions).toHaveLength(2);
  expect(draft).toHaveLength(3);
});

it('discloses quota and read failures without replacing the stored transcript', async () => {
  locks();
  const file = openGuestConversations();
  vi.spyOn(localStorage, 'setItem').mockImplementation(() => { throw new Error('quota'); });
  expect(await file.save(conversations(2))).toMatch(/only in memory/);
  vi.spyOn(localStorage, 'getItem').mockImplementation(() => { throw new Error('disabled'); });
  expect(await openGuestConversations().save([])).toMatch(/Export/);
});

it('exports all chats as JSON and never includes other browser keys', () => {
  vi.useFakeTimers();
  const link = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
  const makeUrl = vi.fn(() => 'blob:unit');
  vi.stubGlobal('URL', class extends URL { static createObjectURL = makeUrl; static revokeObjectURL = vi.fn(); });
  try {
    exportConversations(conversations(24));
    expect(makeUrl.mock.calls.length).toBe(1);
    expect(link.mock.instances[0]).toHaveProperty('download', 'career-bhaiya-conversations.json');
  } finally { vi.runAllTimers(); vi.useRealTimers(); }
});

it('sends bounded excerpts while retaining an early constraint and recent follow-up', () => {
  const all = conversations(30).map(s => s.messages[0]);
  all[29].content = 'Explain the second milestone';
  const sent = buildContext(all);
  expect(sent.length).toBeLessThanOrEqual(12);
  expect(sent[0].content).toContain('Five hours a week');
  expect(sent.at(-1)?.content).toBe('Explain the second milestone');
  expect(all).toHaveLength(30);
});

it('ends a silent connection and keeps tokens received before an idle deadline', async () => {
  vi.useFakeTimers();
  const seen: string[] = [];
  let start = true;
  vi.stubGlobal('fetch', vi.fn(async (_path: string, init: RequestInit) => {
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        if (!start) controller.enqueue(new TextEncoder().encode('event: token\ndata: {"text":"SQL first"}\n\n'));
        init.signal?.addEventListener('abort', () => controller.error(new DOMException('Stopped', 'AbortError')), { once: true });
      },
    });
    return new Response(body, { headers: { 'Content-Type': 'text/event-stream' } });
  }));
  try {
    const cold = streamMentorMessage('Career plan', [], {});
    await vi.advanceTimersByTimeAsync(45001);
    expect((await cold).status).toBe(504);
    start = false;
    const mid = streamMentorMessage('Career plan', [], { onToken: text => seen.push(text) });
    await vi.advanceTimersByTimeAsync(30001);
    expect((await mid).status).toBe(504);
    expect(seen).toEqual(['SQL first']);
  } finally { vi.useRealTimers(); }
});

it('keeps healthy records and requires explicit repair of corrupt or duplicate records', async () => {
  locks();
  const all = conversations(3);
  all[0].updatedAt = 'invalid';
  all[1].messages.push(all[1].messages[0]);
  for (const value of ['{', JSON.stringify([null, ...all, all[2]])]) {
    localStorage.setItem(STORAGE_KEYS.SESSIONS, value);
    const file = openGuestConversations();
    if (value !== '{') {
      expect(file.sessions).toHaveLength(3);
      expect(file.sessions[1].messages).toHaveLength(1);
      expect(file.sessions[0].updatedAt).toBe('');
    }
    expect(await file.save(file.sessions)).toMatch(/Repair/);
    expect(localStorage.getItem(STORAGE_KEYS.SESSIONS)).toBe(value);
    file.allowRepair();
    expect(await file.save(file.sessions)).toBe('');
  }
});

it('restores 110 messages and rejects a new duplicate before writing', async () => {
  locks();
  const file = openGuestConversations();
  const [chat] = conversations(1);
  chat.messages = conversations(110).map(c => c.messages[0]);
  expect(await file.save([chat])).toBe('');
  expect(await file.save([chat, chat])).toMatch(/Duplicate/);
  expect(openGuestConversations().sessions[0].messages).toHaveLength(110);
});

it.each(['', 'event: token\ndata: {broken}\n\n', 'event: done\ndata: {"reply":" "}\n\n'])(
  'rejects incomplete or malformed stream %s', async data => {
    vi.stubGlobal('fetch', async () => new Response(data, { headers: { 'Content-Type': 'text/event-stream' } }));
    expect((await streamMentorMessage('Plan', [], {})).ok).toBe(false);
  }
);

it('enforces the total deadline even while tokens arrive, and cancels the reader', async () => {
  vi.useFakeTimers();
  let timer: ReturnType<typeof setInterval>;
  const cancel = vi.fn(() => clearInterval(timer));
  const tokens: string[] = [];
  vi.stubGlobal('fetch', async () => new Response(new ReadableStream({
    start(c) {
      timer = setInterval(() => c.enqueue(new TextEncoder().encode('event: token\r\ndata: {"text":"x"}\r\n\r\n')), 10);
    }, cancel,
  }), { headers: { 'Content-Type': 'text/event-stream' } }));
  try {
    const result = streamMentorMessage('Plan', [], { onToken: t => tokens.push(t) },
      { deadlines: { firstMs: 20, idleMs: 20, totalMs: 45 } });
    await vi.advanceTimersByTimeAsync(50);
    expect((await result).status).toBe(504);
    expect(tokens).toHaveLength(4);
    expect(cancel).toHaveBeenCalledOnce();
  } finally { vi.useRealTimers(); }
});

it('uses the referenced step from a long reply without modifying the transcript', () => {
  const turns = conversations(19).map(s => s.messages[0]);
  turns[5] = { id: 'step', role: 'model', content: 'Study. '.repeat(600) + 'Milestone 2: build a SQL dashboard' };
  for (const messages of [turns, turns.slice(0, 6)]) {
    const sent = buildContext(messages, 'Explain the second milestone.');
    expect(sent.some(m => m.content.includes('build a SQL dashboard'))).toBe(true);
    expect(sent.every(m => m.content.length <= 2000)).toBe(true);
  }
  expect(turns[5].content.length).toBeGreaterThan(4000);
});
