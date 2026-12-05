import { HealthErrorBody, ModelInfoResponse } from '../types';
import { ApiResult, requestJson } from './apiClient';

export function fetchHealthStatus(): Promise<ApiResult<HealthErrorBody>> {
  return requestJson<HealthErrorBody>('/health');
}

export function fetchModelInfo(): Promise<ApiResult<ModelInfoResponse>> {
  return requestJson<ModelInfoResponse>('/model-info');
}
