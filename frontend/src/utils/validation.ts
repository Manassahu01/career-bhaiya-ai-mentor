import { ChatErrorResponse, PredictionResponse } from '../types';

export const MAX_CHAT_LEN = 2000;
export const MAX_CLIENT_HISTORY = 10;

export const NON_RETRYABLE_CHAT_CODES = new Set([
  'invalid_api_key',
  'model_not_available',
  'quota_exhausted',
  'invalid_input',
  'invalid_request',
]);

export function extractChatValidationMessage(body: ChatErrorResponse | null): string {
  if (body && Array.isArray(body.detail) && body.detail.length > 0) {
    const first = body.detail[0] as { msg?: unknown } | undefined;
    if (first && typeof first.msg === 'string') {
      return `Invalid chat message: ${first.msg.replace(/^Value error,\s*/i, '')}`;
    }
  }
  if (body && body.error && typeof body.error.message === 'string') {
    if (!body.error.message.includes('outside the accepted range')) {
      return body.error.message;
    }
  }
  return 'Invalid chat message: Please enter a non-empty question up to 2,000 characters.';
}

export function extractPredictionValidationFields(body: unknown): string {
  if (body && typeof body === 'object' && Array.isArray((body as { detail?: unknown }).detail)) {
    return (body as { detail: { loc?: unknown }[] }).detail
      .map(d => (Array.isArray(d.loc) ? String(d.loc[d.loc.length - 1]).replace(/_/g, ' ') : ''))
      .filter(Boolean)
      .join(', ');
  }
  return '';
}

export function isValidPredictionResponse(data: unknown): data is PredictionResponse {
  if (!data || typeof data !== 'object') return false;
  const candidate = data as Partial<PredictionResponse>;
  if (candidate.placement_status !== 'Placed' && candidate.placement_status !== 'Not Placed') return false;
  if (typeof candidate.placement_probability !== 'number' || Number.isNaN(candidate.placement_probability)) {
    return false;
  }
  return true;
}
