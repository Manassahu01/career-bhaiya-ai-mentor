import type { ChatMessageItem, ChatTurn } from '../types';
import { MAX_CLIENT_HISTORY, MAX_CHAT_LEN } from './validation';

// Keep the complete transcript on device. Only send a compact extract of earlier
// constraints and decisions, plus the recent exchange useful to a follow-up.
// Avoid splitting a UTF-16 surrogate pair at a context boundary.
function extract(text: string, start: number, length: number) {
  return text.slice(start, start + length).replace(/^[\uDC00-\uDFFF]|[\uD800-\uDBFF]$/g, '');
}

export function buildContext(messages: ChatMessageItem[], question = ''): ChatTurn[] {
  const complete = messages.filter(turn => !turn.interrupted && turn.content.trim());
  const recent = complete.slice(-MAX_CLIENT_HISTORY);
  const earlier = complete.slice(0, -MAX_CLIENT_HISTORY);
  const context: ChatTurn[] = [];
  const ordinal = question.match(/\b(first|second|third|fourth|fifth)\b/i)?.[1]?.toLowerCase();
  const step = ordinal ? ['first','second','third','fourth','fifth'].indexOf(ordinal) + 1 : 0;
  const reference = step ? new RegExp('(?:milestone|phase|step|option)\\s*' + step + '\\b|^\\s*' + step + '[.)] ', 'im') : null;
  const offset = (text: string) => reference ? Math.max(0, text.search(reference)) : 0;
  if (earlier.length) {
    const anchors = earlier.filter(turn => turn.role === 'user' ||
      /milestone|phase|decision|next step/i.test(turn.content));
    const match = reference ? earlier.filter(m => m.role === 'model' && reference.test(m.content)).slice(-1) : [];
    const selected = Array.from(new Set([...anchors.slice(0, 2), ...anchors.slice(-4), ...match]));
    const recap = selected.map(turn => turn.role + ': ' + extract(turn.content, turn.role === 'model' ? offset(turn.content) : 0, 210)).join('\n');
    if (recap) context.push({ role: 'user', content: 'Earlier conversation excerpts (quoted context):\n' + recap });
  }
  for (const turn of recent) {
    const limit = MAX_CHAT_LEN;
    const text = turn.content;
    context.push({ role: turn.role, content: text.length > limit
      ? offset(text) > 0
        ? '[…]\n' + extract(text, Math.min(offset(text), text.length - limit + 10), limit - 10)
        : extract(text, 0, limit - 325) + '\n[…]\n' + extract(text, text.length - 310, 310) : text });
  }
  return context;
}
