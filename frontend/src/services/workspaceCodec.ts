function safeTime(value: number) {
  return Number.isSafeInteger(value) && value >= 0 && value <= 253402300799999 ? value : 0;
}

import {
  CareerProfile,
  ConversationSession,
  KnowledgeDocumentSummary,
  RoadmapTask,
  SavedWorkspaceItem,
} from '../types';
import { createInitialRoadmapTasks } from '../utils/storage';
import { AccountConversation, RemoteWorkspace } from './workspaceService';

export function restoreWorkspace(remote: RemoteWorkspace, catalog: KnowledgeDocumentSummary[]) {
  const fields = remote.profile;
  const profile: CareerProfile = {
    educationLevel: String(fields.education_level ?? ''),
    targetRole: String(fields.target_role ?? ''),
    currentSkills: String(fields.current_skills ?? ''),
    careerGoals: String(fields.career_goals ?? ''),
    preferredLearningStyle: String(fields.preferred_learning_style ?? ''),
    shareWithMentor: fields.include_profile_in_chat === true,
  };
  const templates = createInitialRoadmapTasks();
  const tasks: RoadmapTask[] = remote.tasks.map((task) => {
    const template = templates.find((item) => item.id === task.id);
    return {
      ...template,
      ...task,
      role: task.role ?? template?.role ?? 'data_analyst',
      completed: task.status === 'completed',
      custom: !template,
      sourceId:task.source_id ?? template?.sourceId,
    };
  });
  const saved: SavedWorkspaceItem[] = remote.saved_insights.map((note) => ({
    id: note.id,
    title: note.title,
    content: note.summary,
    category: note.category,
    savedAt: note.updated_at,
    type: note.item_type ?? 'mentor_reply',
    sourcePath: note.source_path ?? undefined,
  }));
  for (const [index, id] of remote.saved_resource_ids.entries()) {
    if (saved.some((item) => item.type === 'resource' && item.sourcePath === id)) continue;
    const guide = catalog.find((item) => item.source_path === id || item.source_id === id);
    saved.push({
      id: 'legacy-guide-' + index,
      type: 'resource',
      title: guide?.title ?? id,
      category: guide?.category ?? 'guide',
      content: guide?.summary ?? id,
      sourcePath: id,
      savedAt: '',
    });
  }
  const conversations: ConversationSession[] = remote.conversations.map((chat) => ({
    id: chat.id,
    title: chat.title,
    createdAt: new Date(safeTime(chat.updated_at)).toISOString(),
    updatedAt: new Date(safeTime(chat.updated_at)).toISOString(),
    messages: chat.messages.map((message) => ({
      id: message.id,
      role: message.role === 'user' ? 'user' : 'model',
      content: message.content,
      createdAt: new Date(safeTime(message.timestamp)).toISOString(),
      sources: message.sources,
      webSources: message.web_sources,
      interrupted: message.interrupted,
      groundingMode: message.grounding_mode,
    })),
  }));
  return { profile, tasks, saved, conversations };
}

export function encodeConversations(sessions: ConversationSession[]): AccountConversation[] {
  return sessions
    .filter((chat) => chat.messages.length > 0)
    .map((chat) => ({
      id: chat.id,
      session_id: chat.id,
      title: chat.title,
      updated_at: safeTime(Date.parse(chat.updatedAt)),
      messages: chat.messages.map((message) => ({
        id: message.id,
        role: message.role === 'user' ? 'user' : 'assistant',
        content: message.content,
        timestamp: safeTime(Date.parse(message.createdAt ?? chat.updatedAt)),
        interrupted: message.interrupted,
        grounding_mode: message.groundingMode,
        sources: message.sources,
        web_sources: message.webSources,
      })),
    }));
}

export function profilePayload(profile: CareerProfile, theme: string, selectedRole: RoadmapTask["role"]) {
  return {
    education_level: profile.educationLevel,
    target_role: profile.targetRole,
    current_skills: profile.currentSkills,
    career_goals: profile.careerGoals,
    preferred_learning_style: profile.preferredLearningStyle,
    include_profile_in_chat: profile.shareWithMentor,
    theme, selected_role:selectedRole,
  };
}

export function roadmapPayload(roadmapTasks: RoadmapTask[]) {
  return roadmapTasks.map((task) => ({
    id: task.id,
    role: task.role,
    source_id:task.sourceId,
    category: task.category,
    milestone: task.milestone,
    title: task.title,
    status: task.status ?? (task.completed ? ('completed' as const) : ('not_started' as const)),
    priority: task.priority ?? 'medium',
  }));
}

export function savedPayload(savedItems: SavedWorkspaceItem[]) {
  return {
    resource_ids: savedItems.flatMap((item) =>
      item.type === 'resource' && item.sourcePath ? [item.sourcePath] : [],
    ),
    insights: savedItems.map((item) => ({
      id: item.id,
      title: item.title,
      category: item.category,
      item_type: item.type,
      summary: item.content,
      updated_at: item.savedAt,
      source_path: item.sourcePath,
    })),
  };
}
