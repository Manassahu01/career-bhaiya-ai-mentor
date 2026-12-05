export type RoadmapRoleKey = 'data_analyst' | 'data_scientist' | 'ml_engineer' | 'software_engineer';

export type RoadmapCategory = 'skills' | 'projects' | 'interview';
export type RoadmapTaskStatus = 'not_started' | 'in_progress' | 'completed';
export type RoadmapTaskPriority = 'low' | 'medium' | 'high';

export interface RoadmapTask {
  id: string;
  role: RoadmapRoleKey;
  category: RoadmapCategory;
  milestone: string;
  title: string;
  completed: boolean;
  status?: RoadmapTaskStatus;
  priority?: RoadmapTaskPriority;
  custom?: boolean;
  sourceId?: string;
}

export type SavedItemType = 'mentor_reply' | 'resource' | 'roadmap_task' | 'conversation';

export interface SavedWorkspaceItem {
  sources?: import('./mentor').MentorSourceReference[];
  webSources?: import('./mentor').MentorSourceReference[];
  id: string;
  type: SavedItemType;
  title: string;
  content: string;
  category: string;
  sourcePath?: string;
  savedAt: string;
}

export interface CareerProfile {
  educationLevel: string;
  targetRole: string;
  currentSkills: string;
  careerGoals: string;
  preferredLearningStyle: string;
  shareWithMentor: boolean;
}

export interface AuthUserSummary {
  id: string;
  email: string;
  display_name: string;
  created_at: string;
}

export interface ActivityEntry {
  id: string;
  kind: 'mentor' | 'predictor' | 'roadmap' | 'saved' | 'profile';
  title: string;
  detail: string;
  timestamp: string;
}

export interface ToastNotification {
  id: string;
  tone: 'info' | 'success' | 'warning' | 'error';
  message: string;
}

export interface ConfirmDialogState {
  title: string;
  message: string;
  confirmLabel: string;
  destructive?: boolean;
  onConfirm: () => void;
}
