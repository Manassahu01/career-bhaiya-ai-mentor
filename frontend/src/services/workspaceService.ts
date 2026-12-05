import { AuthUserSummary, MentorSourceReference, RoadmapRoleKey, RoadmapCategory, RoadmapTaskStatus, RoadmapTaskPriority, SavedItemType } from '../types';
import { ApiResult, requestJson } from './apiClient';

export interface AuthApiResponse {
  authenticated: boolean;
  user: AuthUserSummary | null;
  access_token?: string | null;
}

export function fetchAuthMe(): Promise<ApiResult<AuthApiResponse>> {
  return requestJson<AuthApiResponse>('/api/auth/me');
}

export function registerAccount(payload: {
  email: string;
  password: string;
  display_name?: string;
}): Promise<ApiResult<AuthApiResponse>> {
  return requestJson<AuthApiResponse>('/api/auth/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function loginAccount(payload: {
  email: string;
  password: string;
}): Promise<ApiResult<AuthApiResponse>> {
  return requestJson<AuthApiResponse>('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function logoutAccount(): Promise<ApiResult<{ success: boolean }>> {
  return requestJson<{ success: boolean }>('/api/auth/logout', { method: 'POST' });
}

export interface AccountTask {
  id: string;
  source_id?: string | null;
  role?: RoadmapRoleKey | null;
  category: RoadmapCategory;
  milestone: string;
  title: string;
  status: RoadmapTaskStatus;
  priority: RoadmapTaskPriority;
}
export interface AccountNote {
  id: string;
  title: string;
  category: string;
  summary: string;
  item_type?: SavedItemType;
  source_path?: string | null;
  updated_at: string;
}
export interface AccountConversation {
  id: string;
  title: string;
  session_id: string;
  updated_at: number;
  messages: Array<{
    id: string; role: 'user' | 'assistant'; content: string; timestamp: number;
    interrupted?: boolean; sources?: MentorSourceReference[]; web_sources?: MentorSourceReference[];
    grounding_mode?: 'knowledge_grounded' | 'general_guidance';
  }>;
}
export interface RemoteWorkspace {
  authenticated: boolean;
  profile: Record<string, unknown>;
  tasks: AccountTask[];
  saved_resource_ids: string[];
  saved_insights: AccountNote[];
  conversations: AccountConversation[];
}
export function fetchRemoteWorkspaceState() {
  return requestJson<RemoteWorkspace>('/api/workspace/state');
}

export function syncRemoteProfile(profile: {
  education_level: string;
  target_role: string;
  current_skills: string;
  career_goals: string;
  preferred_learning_style: string;
  include_profile_in_chat: boolean;
  theme: string;
}): Promise<ApiResult<{ success: boolean }>> {
  return requestJson('/api/workspace/profile', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(profile),
  });
}

export function syncRemoteRoadmap(
  tasks: AccountTask[]
): Promise<ApiResult<{ success: boolean }>> {
  return requestJson('/api/workspace/roadmap', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ tasks }),
  });
}

export function syncRemoteSaved(payload: {
  resource_ids: string[];
  insights: AccountNote[];
}): Promise<ApiResult<{ success: boolean }>> {
  return requestJson('/api/workspace/saved', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function syncRemoteConversations(
  conversations: AccountConversation[]
): Promise<ApiResult<{ success: boolean }>> {
  return requestJson('/api/workspace/conversations', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ conversations }),
  });
}

export function deleteRemoteWorkspaceData(): Promise<ApiResult<{ success: boolean }>> {
  return requestJson('/api/workspace/data', { method: 'DELETE' });
}

export function deleteRemoteAccount(): Promise<ApiResult<{ success: boolean; deleted: boolean }>> {
  return requestJson('/api/workspace/account', { method: 'DELETE' });
}
