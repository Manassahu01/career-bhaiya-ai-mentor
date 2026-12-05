import {
  ActivityEntry,
  CareerProfile,
  ConversationSession, MentorSourceReference,
  RoadmapRoleKey,
  RoadmapTask,
  SavedWorkspaceItem,
} from '../types';

export const STORAGE_KEYS = {
  PROFILE: 'career_bhaiya_profile_v1',
  ROADMAP_ROLE: 'career_bhaiya_roadmap_role_v1',
  ROADMAP_TASKS: 'career_bhaiya_roadmap_tasks_v1',
  SAVED_ITEMS: 'career_bhaiya_saved_items_v1',
  ACTIVITY: 'career_bhaiya_activity_v1',
  SESSIONS: 'career_bhaiya_chat_sessions_v1',
  STREAMING_PREF: 'career_bhaiya_streaming_v1',
} as const;

export const DEFAULT_PROFILE: CareerProfile = {
  educationLevel: '',
  targetRole: '',
  currentSkills: '',
  careerGoals: '',
  preferredLearningStyle: '',
  shareWithMentor: false,
};

export function readJsonStorage<T>(key: string, fallback: T): T {
  try {
    const raw = window.localStorage?.getItem(key);
    if (!raw) return fallback;
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

export function writeJsonStorage<T>(key: string, value: T): void {
  try {
    window.localStorage?.setItem(key, JSON.stringify(value));
  } catch {
    // Ignore quota or disabled localStorage errors cleanly
  }
}

export function removeStorageKey(key: string): void {
  try {
    window.localStorage?.removeItem(key);
  } catch {
    // Ignore storage restrictions
  }
}

export const ROADMAP_ROLE_LABELS: Record<RoadmapRoleKey, string> = {
  data_analyst: 'Data Analyst',
  data_scientist: 'Junior Data Scientist',
  ml_engineer: 'ML Engineer',
  software_engineer: 'Software Engineer (SDE)',
};

export const DEFAULT_ROADMAP_TEMPLATES: Record<RoadmapRoleKey, Omit<RoadmapTask, 'completed'>[]> = {
  data_analyst: [
    {
      id: 'da-skill-1',
      role: 'data_analyst',
      category: 'skills',
      milestone: 'Phase 1 · Foundations',
      title: 'Practice SQL joins, GROUP BY, CTEs, and window functions (ROW_NUMBER, RANK, LAG)',
      sourceId: 'kb-skills-roadmap',
    },
    {
      id: 'da-skill-2',
      role: 'data_analyst',
      category: 'skills',
      milestone: 'Phase 1 · Foundations',
      title: 'Build pandas data-cleaning scripts separating missingness from invalid ranges',
      sourceId: 'kb-skills-roadmap',
    },
    {
      id: 'da-proj-1',
      role: 'data_analyst',
      category: 'projects',
      milestone: 'Phase 2 · Portfolio Proof',
      title: 'Publish a cohort/funnel EDA case study with a BI dashboard and written executive memo',
      sourceId: 'kb-skills-projects',
    },
    {
      id: 'da-int-1',
      role: 'data_analyst',
      category: 'interview',
      milestone: 'Phase 3 · Interview Readiness',
      title: 'Prepare 1-page ATS resume bullets and practice 5 live SQL debugging problems',
      sourceId: 'kb-prep-resume-internships',
    },
  ],
  data_scientist: [
    {
      id: 'ds-skill-1',
      role: 'data_scientist',
      category: 'skills',
      milestone: 'Phase 1 · Quantitative Core',
      title: 'Review probability, confidence intervals (bootstrap & Wilson), and leakage prevention',
      sourceId: 'kb-skills-roadmap',
    },
    {
      id: 'ds-skill-2',
      role: 'data_scientist',
      category: 'skills',
      milestone: 'Phase 1 · Quantitative Core',
      title: 'Implement scikit-learn Pipeline + ColumnTransformer with calibrated baseline metrics',
      sourceId: 'kb-career-data-roles',
    },
    {
      id: 'ds-proj-1',
      role: 'data_scientist',
      category: 'projects',
      milestone: 'Phase 2 · Portfolio Proof',
      title: 'Document subgroup error analysis, ROC/PR-AUC trade-offs, and dataset caveats in README',
      sourceId: 'kb-skills-projects',
    },
    {
      id: 'ds-int-1',
      role: 'data_scientist',
      category: 'interview',
      milestone: 'Phase 3 · Interview Readiness',
      title: 'Drill bias-variance, precision/recall, and SQL feature-aggregation interview prompts',
      sourceId: 'kb-prep-interviews',
    },
  ],
  ml_engineer: [
    {
      id: 'mle-skill-1',
      role: 'ml_engineer',
      category: 'skills',
      milestone: 'Phase 1 · Systems & Modeling',
      title: 'Separate offline training pipelines from read-only FastAPI inference services',
      sourceId: 'kb-career-data-roles',
    },
    {
      id: 'mle-skill-2',
      role: 'ml_engineer',
      category: 'skills',
      milestone: 'Phase 1 · Systems & Modeling',
      title: 'Add Pydantic validation, artifact checksum checks, and clean RAG prompt hygiene',
      sourceId: 'kb-skills-projects',
    },
    {
      id: 'mle-proj-1',
      role: 'ml_engineer',
      category: 'projects',
      milestone: 'Phase 2 · Production Deployment',
      title: 'Containerize model + web UI with non-root multi-stage Docker and CI smoke tests',
      sourceId: 'kb-skills-projects',
    },
    {
      id: 'mle-int-1',
      role: 'ml_engineer',
      category: 'interview',
      milestone: 'Phase 3 · Architecture Defense',
      title: 'Practice explaining model evaluation, 503 failure modes, and project viva trade-offs',
      sourceId: 'kb-prep-interviews',
    },
  ],
  software_engineer: [
    {
      id: 'swe-skill-1',
      role: 'software_engineer',
      category: 'skills',
      milestone: 'Phase 1 · CS Fundamentals',
      title: 'Master arrays, hash maps, trees, graphs, DBMS normalization, OS & HTTP/REST basics',
      sourceId: 'kb-career-backgrounds',
    },
    {
      id: 'swe-proj-1',
      role: 'software_engineer',
      category: 'projects',
      milestone: 'Phase 2 · Full-Stack Build',
      title: 'Ship a tested REST API + typed React/TypeScript app with clean README architecture notes',
      sourceId: 'kb-skills-projects',
    },
    {
      id: 'swe-int-1',
      role: 'software_engineer',
      category: 'interview',
      milestone: 'Phase 3 · Interview Readiness',
      title: 'Prepare 4 STAR behavioral stories and a 90-second self-introduction',
      sourceId: 'kb-prep-interviews',
    },
  ],
};

export function createInitialRoadmapTasks(): RoadmapTask[] {
  const all: RoadmapTask[] = [];
  (Object.keys(DEFAULT_ROADMAP_TEMPLATES) as RoadmapRoleKey[]).forEach(roleKey => {
    DEFAULT_ROADMAP_TEMPLATES[roleKey].forEach(item => {
      all.push({ ...item, completed: false });
    });
  });
  return all;
}

export function validDate(value: unknown): value is string {
  if (typeof value !== 'string') return false;
  const time = Date.parse(value);
  return Number.isFinite(time) && time >= 0 && time <= 253402300799999;
}

export function uniqueRecords<T extends { id: string }>(items: T[]): T[] {
  const seen = new Set<string>();
  return items.filter(item => {
    if (typeof item?.id !== 'string' || !item.id.trim() || seen.has(item.id)) return false;
    seen.add(item.id);
    return true;
  });
}

function scalarFields(record: object) {
  return Object.values(record).every(value => value == null || typeof value !== 'object');
}

export function checkedSources(raw: unknown, web = false): MentorSourceReference[] {
  if (!Array.isArray(raw)) return [];
  const seen = new Set<string>();
  return raw.filter((src): src is MentorSourceReference => {
    if (!src || !scalarFields(src) || typeof src.title !== 'string' || !src.title.trim() ||
        typeof src.source_id !== 'string' || !src.source_id.trim() || seen.has(src.source_id) ||
        typeof src.category !== 'string') return false;
    if (web && (typeof src.url !== 'string' || !/^https?:\/\//i.test(src.url))) return false;
    seen.add(src.source_id);
    return true;
  });
}

export function sanitizeSessions(raw: unknown): ConversationSession[] {
  if (!Array.isArray(raw)) return [];
  return uniqueRecords(raw.filter((s): s is ConversationSession =>
    s && typeof s.title === 'string' && Array.isArray(s.messages)
  )).map(session => ({
    ...session,
    createdAt: validDate(session.createdAt) ? session.createdAt : '',
    updatedAt: validDate(session.updatedAt) ? session.updatedAt : '',
    messages: uniqueRecords(session.messages.filter(m =>
      m && typeof m.content === 'string' && (m.role === 'user' || m.role === 'model')
    )).map(message => {
      const next = { ...message };
      if (next.createdAt !== undefined && !validDate(next.createdAt)) delete next.createdAt;
      if (next.searchDisclosure != null && typeof next.searchDisclosure !== 'string') delete next.searchDisclosure;
      for (const key of ['sources', 'webSources'] as const) {
        const refs = next[key];
        if (!Array.isArray(refs)) { delete next[key]; continue; }
        next[key] = checkedSources(refs, key === 'webSources');
      }
      return next;
    }),
  }));
}

export function sanitizeSavedItems(raw: unknown): SavedWorkspaceItem[] {
  if (!Array.isArray(raw)) return [];
  return uniqueRecords(raw.filter((item): item is SavedWorkspaceItem =>
    item && typeof item.title === 'string' && typeof item.content === 'string' &&
    typeof item.category === 'string' && scalarFields({...item, sources: null, webSources: null}) &&
    [item.sources, item.webSources].every(refs => refs === undefined || Array.isArray(refs) &&
      refs.every(s => s && scalarFields(s) && typeof s.title === 'string' && typeof s.source_id === 'string'))
  ));
}

export function sanitizeActivity(raw: unknown): ActivityEntry[] {
  if (!Array.isArray(raw)) return [];
  return uniqueRecords(raw.filter((item): item is ActivityEntry =>
    item && typeof item.title === 'string' && scalarFields(item)
  ));
}
