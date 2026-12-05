import { useState } from 'react';
export function useClipboard() {
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [copyError, setCopyError] = useState(false);
  async function copy(text: string, id: string) {
    setCopyError(false);
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId((previous) => (previous === id ? null : previous)), 1800);
    } catch {
      setCopyError(true);
    }
  }
  return { copiedId, copy, copyError };
}
