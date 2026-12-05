import type { ConversationSession } from '../types';
import { sanitizeSessions, STORAGE_KEYS, uniqueRecords } from './storage';

// getRandomValues also works on a local HTTP origin.
export function newId() {
  return Array.from(crypto.getRandomValues(new Uint32Array(4)), n => n.toString(16).padStart(8, '0')).join('');
}

const key = STORAGE_KEYS.SESSIONS;
const volatile = 'Storage is unavailable or full. This transcript is only in memory. Export your chats before refreshing.';
const conflict = 'Chat history changed in another tab. Export this tab’s chats before reloading to see the saved version.';

// On LAN HTTP origins Web Locks may be unavailable. IndexedDB serializes
// read/write transactions on one object store across tabs and holds no transcripts.
function withStorageLock<T>(storageKey: string, write: () => T): Promise<T> {
  if (navigator.locks) return navigator.locks.request(storageKey, write);
  return new Promise((resolve, reject) => {
    const open = indexedDB.open('career-bhaiya-storage-locks', 1);
    open.onupgradeneeded = () => open.result.createObjectStore('locks');
    open.onerror = () => reject(open.error);
    open.onsuccess = () => {
      const db = open.result;
      const transaction = db.transaction('locks', 'readwrite');
      let result: T;
      transaction.onabort = () => { db.close(); reject(transaction.error); };
      transaction.oncomplete = () => { db.close(); resolve(result); };
      const request = transaction.objectStore('locks').get(storageKey);
      request.onsuccess = () => {
        try { result = write(); }
        catch { transaction.abort(); }
      };
    };
  });
}

export function openGuestField(storageKey: string) {
  let baseline: string | null = null;
  let readable = false;
  let initial: unknown = null;
  try {
    baseline = localStorage.getItem(storageKey);
    initial = baseline === null ? null : JSON.parse(baseline);
    readable = true;
  } catch { /* Preserve unreadable storage for recovery. */ }

  async function save(value: unknown): Promise<'saved' | 'conflict' | 'unavailable'> {
    if (!readable && baseline !== null) return 'unavailable';
    try {
      return await withStorageLock(storageKey, () => {
        if (localStorage.getItem(storageKey) !== baseline) return 'conflict';
        const serialized = JSON.stringify(value);
        if (baseline !== serialized) localStorage.setItem(storageKey, serialized);
        baseline = serialized;
        readable = true;
        return 'saved';
      });
    } catch {
      return 'unavailable';
    }
  }
  const changed = () => {
    try { return localStorage.getItem(storageKey) !== baseline; }
    catch { return false; }
  };
  let initialCheck: boolean | undefined;
  function saveWorkspace(value: unknown) {
    // If hydration dropped invalid data, never serialize the reduced copy over it.
    initialCheck ??= baseline === null || JSON.stringify(initial) === JSON.stringify(value);
    if (!initialCheck || Array.isArray(value) && uniqueRecords(value).length !== value.length)
      return Promise.resolve('invalid' as const);
    return save(value);
  }
  return { initial, original: baseline, changed, save, saveWorkspace,
    allowRepair: () => { readable = true; },
  };
}

export function openGuestConversations() {
  const field = openGuestField(key);
  const parsed = field.initial ?? [];
  const sessions = sanitizeSessions(parsed);
  let invalid = field.original !== null && (field.initial === null || JSON.stringify(parsed) !== JSON.stringify(sessions));
  const damaged = 'Invalid dates, records or duplicate IDs in saved chats. Valid messages are available. Export both copies before choosing Repair.';
  async function save(next: ConversationSession[]): Promise<string> {
    if (invalid) return damaged;
    if (uniqueRecords(next).length !== next.length || next.some(s => uniqueRecords(s.messages).length !== s.messages.length))
      return 'Duplicate IDs. Chats could not be saved. Export before reloading.';
    const status = await field.save(next);
    return status === 'saved' ? '' : status === 'conflict' ? conflict : volatile;
  }
  return { sessions, save,
    get damaged() { return invalid ? damaged : ''; },
    allowRepair() { invalid = false; field.allowRepair(); },
    conflict: () => field.changed() ? conflict : '',
    exportOriginal: () => download(field.original ?? '', 'career-bhaiya-original.txt'),
  };
}

export function exportConversations(sessions: ConversationSession[]): void {
  download(JSON.stringify({ version: 1, conversations: sessions }, null, 2), 'career-bhaiya-conversations.json');
}

export function download(text: string, filename: string) {
  const blob = new Blob([text], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
