import { PredictionResponse, StudentInput } from '../types';
import { ApiResult, requestJson } from './apiClient';

/**
 * Fixed field order sent to POST /predict.
 * `gender` and `student_id` are intentionally omitted and never collected.
 */
export const REQUEST_ORDER = [
  'branch',
  'study_hours',
  'attendance',
  'sleep_hours',
  'internet_usage',
  'assignments_completed',
  'previous_score',
  'extracurricular',
  'exam_score',
] as const;

export function buildPredictionPayload(
  current: StudentInput,
  strings: Record<string, string>
): Record<string, string | number> {
  const raw: Record<string, string | number> = {
    branch: current.branch || 'CSE',
    study_hours: parseFloat(strings.study_hours ?? String(current.study_hours)),
    attendance: parseFloat(strings.attendance ?? String(current.attendance)),
    sleep_hours: parseFloat(strings.sleep_hours ?? String(current.sleep_hours)),
    internet_usage: parseFloat(strings.internet_usage ?? String(current.internet_usage)),
    assignments_completed: parseInt(strings.assignments_completed ?? String(current.assignments_completed), 10),
    previous_score: parseFloat(strings.previous_score ?? String(current.previous_score)),
    extracurricular: current.extracurricular || 'Yes',
  };
  if (!current.early) {
    raw.exam_score = parseFloat(strings.exam_score ?? String(current.exam_score));
  }
  const ordered: Record<string, string | number> = {};
  REQUEST_ORDER.forEach(k => {
    if (k in raw && raw[k] !== undefined) ordered[k] = raw[k];
  });
  return ordered;
}

export function predictPlacement(
  payload: Record<string, string | number>
): Promise<ApiResult<PredictionResponse>> {
  return requestJson<PredictionResponse>('/predict', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}
