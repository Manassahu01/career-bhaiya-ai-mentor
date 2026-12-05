import { useState, useEffect, useCallback } from 'react';
import {
  ActivityEntry,

  CareerPlanSuggestedTask,
  CareerProfile,
  CareerProfileContextPayload,
  RoadmapCategory,
  RoadmapRoleKey,
  RoadmapTask,
  SavedWorkspaceItem,
  ToastNotification,
} from '../types';
import {
  createInitialRoadmapTasks,
  DEFAULT_PROFILE,
  readJsonStorage,

  uniqueRecords, sanitizeActivity,
  sanitizeSavedItems,
  STORAGE_KEYS,

} from '../utils/storage';
import { download, openGuestField, newId } from '../utils/guestConversations';

export function useWorkspaceStore() {
  const [guestFields] = useState(() => new Map<string, ReturnType<typeof openGuestField>>([
    STORAGE_KEYS.PROFILE, STORAGE_KEYS.ROADMAP_ROLE, STORAGE_KEYS.ROADMAP_TASKS,
    STORAGE_KEYS.SAVED_ITEMS, STORAGE_KEYS.ACTIVITY, STORAGE_KEYS.STREAMING_PREF,
  ].map(key => [key, openGuestField(key)] as const)));
  const [workspaceWriteIssues, setWorkspaceWriteIssues] = useState<Record<string, string>>({});
  const persist = useCallback((key: string, value: unknown) => {
    const field = guestFields.get(key);
    if (!field) return;
    void field.saveWorkspace(value).then(status => {
      const message = status === 'conflict' ? 'A newer version was saved in another tab.'
        : status === 'invalid' ? 'Invalid records or duplicate IDs. The original is unchanged.'
        : status === 'unavailable' ? 'Browser storage is unavailable or full.' : '';
      setWorkspaceWriteIssues(previous => {
        if ((previous[key] ?? '') === message) return previous;
        return { ...previous, [key]: message };
      });
    });
  }, [guestFields]);

  useEffect(() => {
    const changed = (event: StorageEvent) => {
      for (const [key, field] of guestFields) {
        if ((!event.key || key === event.key) && field.changed()) {
          setWorkspaceWriteIssues(previous => ({ ...previous, [key]: 'Workspace changed in another tab.' }));
        }
      }
    };
    window.addEventListener('storage', changed);
    return () => window.removeEventListener('storage', changed);
  }, [guestFields]);

  const [profile, setProfile] = useState<CareerProfile>(() => ({
    ...DEFAULT_PROFILE,
    ...Object.fromEntries(Object.entries(readJsonStorage<Partial<CareerProfile>>(STORAGE_KEYS.PROFILE, {}) ?? {})
      .filter(([key, value]) => key in DEFAULT_PROFILE && typeof value === typeof DEFAULT_PROFILE[key as keyof CareerProfile])),
  }));
  const [selectedRole, setSelectedRole] = useState<RoadmapRoleKey>(() => {
    const stored = readJsonStorage<string>(STORAGE_KEYS.ROADMAP_ROLE, 'data_analyst');
    return stored === 'data_scientist' || stored === 'ml_engineer' || stored === 'software_engineer'
      ? stored
      : 'data_analyst';
  });
  const [roadmapTasks, setRoadmapTasks] = useState<RoadmapTask[]>(() => {
    const stored = readJsonStorage<RoadmapTask[] | null>(STORAGE_KEYS.ROADMAP_TASKS, null);
    return Array.isArray(stored) ? uniqueRecords(stored.filter(task => task && typeof task.title === "string" && typeof task.milestone === "string" && typeof task.id === "string" && typeof task.category === "string")) : createInitialRoadmapTasks();
  });
  const [savedItems, setSavedItems] = useState<SavedWorkspaceItem[]>(() =>
    sanitizeSavedItems(readJsonStorage<unknown>(STORAGE_KEYS.SAVED_ITEMS, []))
  );
  const [activity, setActivity] = useState<ActivityEntry[]>(() =>
    sanitizeActivity(readJsonStorage<unknown>(STORAGE_KEYS.ACTIVITY, []))
  );
  const [streamingEnabled, setStreamingEnabled] = useState<boolean>(() =>
    readJsonStorage<boolean>(STORAGE_KEYS.STREAMING_PREF, true)
  );
  const [toasts, setToasts] = useState<ToastNotification[]>([]);

  useEffect(() => {
    persist(STORAGE_KEYS.PROFILE, profile);
  }, [profile, persist]);

  useEffect(() => {
    persist(STORAGE_KEYS.ROADMAP_ROLE, selectedRole);
  }, [selectedRole, persist]);

  useEffect(() => {
    persist(STORAGE_KEYS.ROADMAP_TASKS, roadmapTasks);
  }, [roadmapTasks, persist]);

  useEffect(() => {
    persist(STORAGE_KEYS.SAVED_ITEMS, savedItems);
  }, [savedItems, persist]);

  useEffect(() => {
    persist(STORAGE_KEYS.ACTIVITY, activity);
  }, [activity, persist]);

  useEffect(() => {
    persist(STORAGE_KEYS.STREAMING_PREF, streamingEnabled);
  }, [streamingEnabled, persist]);

  const notify = useCallback((message: string, tone: ToastNotification['tone'] = 'info') => {
    const id = `toast-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setToasts(prev => [...prev.slice(-2), { id, tone, message }]);
    setTimeout(() => {
      setToasts(prev => prev.filter(t => t.id !== id));
    }, 3500);
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts(prev => prev.filter(t => t.id !== id));
  }, []);

  const recordActivity = useCallback((kind: ActivityEntry['kind'], title: string, detail: string) => {
    setActivity(prev =>
      [
        {
          id: `act-${newId()}`,
          kind,
          title,
          detail,
          timestamp: new Date().toISOString(),
        },
        ...prev,
      ].slice(0, 20)
    );
  }, []);

  const updateProfile = useCallback(
    (next: CareerProfile) => {
      setProfile(next);
      recordActivity('profile', 'Updated Career Profile', next.targetRole || 'Workspace profile updated');
      notify('Career profile updated.', 'success');
    },
    [notify, recordActivity]
  );

  const getOptInMentorProfile = useCallback((): CareerProfileContextPayload | undefined => {
    if (!profile.shareWithMentor) return undefined;
    const payload: CareerProfileContextPayload = {
      education_level: profile.educationLevel.trim(),
      target_role: profile.targetRole.trim(),
      current_skills: profile.currentSkills.trim(),
      career_goals: profile.careerGoals.trim(),
      preferred_learning_style: profile.preferredLearningStyle.trim(),
    };
    const hasAny = Object.values(payload).some(Boolean);
    return hasAny ? payload : undefined;
  }, [profile]);

  const toggleRoadmapTask = useCallback(
    (taskId: string) => {
      const current = roadmapTasks.find(task => task.id === taskId);
      if (!current) return;
      recordActivity('roadmap',current.completed ? 'Reopened roadmap milestone' : 'Completed roadmap milestone',current.title);
      setRoadmapTasks(prev => prev.map(task => task.id === taskId ? {
        ...task, completed:!task.completed, status:task.completed ? 'in_progress' : 'completed'
      } : task));
    }, [recordActivity,roadmapTasks]
  );

  const addRoadmapTask = useCallback(
    (role: RoadmapRoleKey, category: RoadmapCategory, milestone: string, title: string) => {
      const cleaned = title.trim();
      if (!cleaned) return;
      const newTask: RoadmapTask = {
        id: `custom-${newId()}`,
        role,
        category,
        milestone: milestone.trim() || 'Custom Milestone',
        title: cleaned,
        completed: false,
        status: 'not_started',
        priority: 'medium',
        custom: true,
      };
      setRoadmapTasks(prev => [...prev, newTask]);
      recordActivity('roadmap', 'Added roadmap task', cleaned);
      notify('Added task to learning roadmap.', 'success');
    },
    [notify, recordActivity]
  );

  const addApprovedPlanTasks = useCallback(
    (role: RoadmapRoleKey, approved: CareerPlanSuggestedTask[], sourceId?: string) => {
      const cleaned = approved.filter(item => item.title.trim().length >= 3);
      if (cleaned.length === 0) return;
      const now = newId();
      const newTasks: RoadmapTask[] = cleaned.map((item, idx) => ({
        id: `ai-plan-${now}-${idx}`,
        role,
        category: item.category,
        milestone: item.milestone.trim() || 'AI Action Plan',
        title: item.title.trim(),
        completed: false,
        status: 'not_started',
        priority: 'medium',
        custom: true,
        sourceId,
      }));
      setRoadmapTasks(prev => [...prev, ...newTasks]);
      recordActivity(
        'roadmap',
        'Approved Learning Plan',
        `Added ${newTasks.length} ${newTasks.length === 1 ? 'task' : 'tasks'} to roadmap`
      );
      notify(`Added ${newTasks.length} approved ${newTasks.length === 1 ? 'task' : 'tasks'} to your roadmap.`, 'success');
    },
    [notify, recordActivity]
  );

  const updateRoadmapTaskTitle = useCallback((taskId: string, title: string) => {
    const cleaned = title.trim();
    if (!cleaned) return;
    setRoadmapTasks(prev => prev.map(t => (t.id === taskId ? { ...t, title: cleaned } : t)));
  }, []);

  const deleteRoadmapTask = useCallback(
    (taskId: string) => {
      setRoadmapTasks(prev => prev.filter(t => t.id !== taskId));
      notify('Removed roadmap task.', 'info');
    },
    [notify]
  );

  const saveWorkspaceItem = useCallback(
    (item: Omit<SavedWorkspaceItem, 'id' | 'savedAt'>) => {
      const normalizedTitle = item.title.trim();
      if (item.content.length > 32000 || savedItems.length >= 150) {
        notify('This item exceeds the workspace limit. Save a shorter reply or remove an older item.', 'warning');
        return;
      }
      if (savedItems.some(existing => existing.title === normalizedTitle && existing.content === item.content)) {
        notify('Already saved to your workspace.', 'info');
        return;
      }
      const entry = {...item, title:normalizedTitle, id:newId(), savedAt:new Date().toISOString()};
      setSavedItems(previous => [entry,...previous]);
      recordActivity('saved','Saved to workspace',normalizedTitle);
      notify('Saved to workspace.','success');
    },
    [notify, recordActivity, savedItems]
  );

  const deleteSavedItem = useCallback(
    (id: string) => {
      setSavedItems(prev => prev.filter(i => i.id !== id));
      notify('Removed saved item.', 'info');
    },
    [notify]
  );

  const clearRoadmap = useCallback(() => {
    setRoadmapTasks(createInitialRoadmapTasks());
    notify('Roadmap progress reset to defaults.', 'info');
  }, [notify]);

  const clearSavedWorkspace = useCallback(() => {
    setSavedItems([]);
    notify('Cleared saved workspace items.', 'info');
  }, [notify]);

  const clearProfile = useCallback(() => {
    setProfile(DEFAULT_PROFILE);
    notify('Career profile cleared.', 'info');
  }, [notify]);

  const clearActivity = useCallback(() => {
    setActivity([]);
  }, []);

  const roleTasks = roadmapTasks.filter(t => t.role === selectedRole);
  const completedCount = roleTasks.filter(t => t.completed).length;
  const completionPct = roleTasks.length > 0 ? Math.round((completedCount / roleTasks.length) * 100) : 0;

  return {
    exportWorkspace: () => download(JSON.stringify({
      profile, selectedRole, roadmapTasks, savedItems, activity, streamingEnabled,
      original: Object.fromEntries(Array.from(guestFields, ([key, field]) => [key, field.original])),
    }, null, 2), 'career-bhaiya-workspace.json'),
    workspaceWriteNotice: Object.values(workspaceWriteIssues).find(Boolean),
    profile,
    updateProfile,
    getOptInMentorProfile,
    selectedRole,
    setSelectedRole,
    roadmapTasks,
    roleTasks,
    completedCount,
    completionPct,
    toggleRoadmapTask,
    addRoadmapTask,
    addApprovedPlanTasks,
    updateRoadmapTaskTitle,
    deleteRoadmapTask,
    savedItems,
    saveWorkspaceItem,
    deleteSavedItem,
    activity,
    recordActivity,
    clearActivity,
    clearChatActivity: () => setActivity(items => items.filter(item => item.kind !== "mentor")),
    streamingEnabled,
    setStreamingEnabled,
    clearRoadmap,
    clearSavedWorkspace,
    clearProfile,
    toasts,
    notify,
    dismissToast,
  };
}
