import React, { useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import {
  CareerPlanSuggestedTask,
  CareerProfile,
  ConfirmDialogState,
  RoadmapCategory,
  RoadmapRoleKey,
  RoadmapTask,
  SavedWorkspaceItem,
  SupportDomainKey,
} from '../../types';
import { ROADMAP_ROLE_LABELS } from '../../utils/storage';
import { Icon } from '../common/Icon';
import { AnimatedProgressBar, EDITORIAL_EASE, EditorialStage } from '../common/MotionPrimitives';
import { CareerPlanAssistantPanel } from './CareerPlanAssistantPanel';

interface RoadmapViewProps {
  onOpenGuide:(source:string) => void;
  visible: boolean;
  selectedRole: RoadmapRoleKey;
  profile: CareerProfile;
  onSelectRole: (role: RoadmapRoleKey) => void;
  tasks: RoadmapTask[];
  completedCount: number;
  completionPct: number;
  onToggleTask: (id: string) => void;
  onAddTask: (role: RoadmapRoleKey, category: RoadmapCategory, milestone: string, title: string) => void;
  onApprovePlanTasks: (role: RoadmapRoleKey, tasks: CareerPlanSuggestedTask[], sourceId?: string) => void;
  onUpdateTaskTitle: (id: string, title: string) => void;
  onDeleteTask: (id: string) => void;
  onSaveTask: (item: Omit<SavedWorkspaceItem, 'id' | 'savedAt'>) => void;
  onAskMentor: (prompt: string, category: SupportDomainKey) => void;
  onRequestConfirm: (dialog: ConfirmDialogState) => void;
  onResetRoadmap: () => void;
}

const CATEGORY_LABELS: Record<RoadmapCategory | 'all', string> = {
  all: 'All areas',
  skills: 'Skills',
  projects: 'Projects',
  interview: 'Interview prep',
};

export const RoadmapView: React.FC<RoadmapViewProps> = ({
  visible, onOpenGuide,
  selectedRole,
  profile,
  onSelectRole,
  tasks,
  completedCount,
  completionPct,
  onToggleTask,
  onAddTask,
  onApprovePlanTasks,
  onUpdateTaskTitle,
  onDeleteTask,
  onSaveTask,
  onAskMentor,
  onRequestConfirm,
  onResetRoadmap,
}) => {
  const [catFilter, setCatFilter] = useState<RoadmapCategory | 'all'>('all');
  const [newTitle, setNewTitle] = useState('');
  const [newCategory, setNewCategory] = useState<RoadmapCategory>('skills');
  const [newMilestone, setNewMilestone] = useState('Custom Milestone');
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editDraft, setEditDraft] = useState('');
  const [collapsedPhases, setCollapsedPhases] = useState<Record<string, boolean>>({});

  const visibleTasks = catFilter === 'all' ? tasks : tasks.filter(t => t.category === catFilter);

  const phaseGroups = useMemo(() => {
    const map = new Map<string, RoadmapTask[]>();
    for (const task of visibleTasks) {
      const key = task.milestone || 'General';
      const arr = map.get(key) ?? [];
      arr.push(task);
      map.set(key, arr);
    }
    return [...map.entries()];
  }, [visibleTasks]);

  const nextRecommendedTask = useMemo(() => tasks.find(t => !t.completed) ?? null, [tasks]);

  const handleAdd = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    onAddTask(selectedRole, newCategory, newMilestone, newTitle);
    setNewTitle('');
  };

  return (
    <EditorialStage
      id="roadmap-section"
      className="view view--roadmap"
      dataView="roadmap"
      ariaLabelledBy="roadmapHeading"
      visible={visible}
    >
      <header className="view-header">
        <div>
          
          <h2 id="roadmapHeading" className="view-header__title">
            Learning Roadmap
          </h2>
          <p className="view-header__sub">
            Choose a track and work through its milestones at your pace.
          </p>
        </div>

        <button
          type="button"
          className="btn btn--quiet btn--sm"
          onClick={() =>
            onRequestConfirm({
              title: 'Reset roadmap progress?',
              message: 'This restores default role tasks and clears completed checkmarks across all tracks.',
              confirmLabel: 'Reset roadmap',
              destructive: true,
              onConfirm: onResetRoadmap,
            })
          }
        >
          <Icon name="reset" size={14} />
          Reset defaults
        </button>
      </header>

      <div className="role-tabs" role="tablist" aria-label="Target career roles">
        {(Object.keys(ROADMAP_ROLE_LABELS) as RoadmapRoleKey[]).map(roleKey => (
          <button
            key={roleKey}
            type="button"
            role="tab"
            aria-selected={selectedRole === roleKey}
            data-roadmap-role={roleKey}
            className={`role-tab ${selectedRole === roleKey ? 'is-active' : ''}`}
            onClick={() => onSelectRole(roleKey)}
          >
            {ROADMAP_ROLE_LABELS[roleKey]}
          </button>
        ))}
      </div>

      <div className="roadmap-progress panel">
        <div className="roadmap-progress__top">
          <div>
            <strong>{ROADMAP_ROLE_LABELS[selectedRole]}</strong>
            <span className="roadmap-progress__meta">
              {` · ${completedCount} of ${tasks.length} tasks complete`}
            </span>
          </div>
          <span className="roadmap-progress__pct">{completionPct}%</span>
        </div>
        <AnimatedProgressBar percent={completionPct} label={`${ROADMAP_ROLE_LABELS[selectedRole]} completion`} />
        {nextRecommendedTask && (
          <div className="roadmap-next-bar">
            <span>
              <strong>Up next:</strong> {nextRecommendedTask.title}
            </span>
            <button
              type="button"
              className="btn btn--quiet btn--sm"
              onClick={() =>
                onAskMentor(`Help me break down how to finish this milestone: ${nextRecommendedTask.title}`, 'career')
              }
            >
              Ask Assistant
            </button>
          </div>
        )}
      </div>

      <div className="filter-pills" role="group" aria-label="Filter tasks by category">
        {(Object.keys(CATEGORY_LABELS) as (RoadmapCategory | 'all')[]).map(cat => (
          <button
            key={cat}
            type="button"
            className={`filter-pill ${catFilter === cat ? 'is-active' : ''}`}
            onClick={() => setCatFilter(cat)}
          >
            {CATEGORY_LABELS[cat]}
          </button>
        ))}
      </div>

      {visibleTasks.length === 0 ? (
        <div className="empty-state panel">
          <Icon name="map" size={24} />
          <h3>No tasks in this category yet</h3>
          <p>Switch filters or add a custom milestone below for {ROADMAP_ROLE_LABELS[selectedRole]}.</p>
        </div>
      ) : (
        <div className="roadmap-phases roadmap-list" aria-label="Roadmap checklist">
          {phaseGroups.map(([phaseName, phaseTasks]) => {
            const doneInPhase = phaseTasks.filter(t => t.completed).length;
            const isCollapsed = Boolean(collapsedPhases[phaseName]);
            return (
              <div key={phaseName} className="roadmap-phase">
                <button
                  type="button"
                  className="roadmap-phase__head"
                  aria-expanded={!isCollapsed}
                  onClick={() => setCollapsedPhases(prev => ({ ...prev, [phaseName]: !prev[phaseName] }))}
                >
                  <span className="roadmap-phase__title-wrap">
                    <Icon name={isCollapsed ? 'chevronRight' : 'chevronDown'} size={15} />
                    <span className="roadmap-phase__title">{phaseName}</span>
                  </span>
                  <span className="roadmap-phase__count">
                    {doneInPhase}/{phaseTasks.length} complete
                  </span>
                </button>

                {!isCollapsed && (
                  <ul className="roadmap-phase__list">
                    {phaseTasks.map(task => {
                      const isEditing = editingId === task.id;
                      return (
                        <motion.li
                          key={task.id}
                          layout
                          className={`roadmap-item ${task.completed ? 'is-done' : ''}`}
                          initial={false}
                          animate={{ opacity: 1 }}
                          transition={{ duration: 0.18, ease: EDITORIAL_EASE }}
                        >
                          <div className="roadmap-item__main">
                            <input
                              id={`task-${task.id}`}
                              type="checkbox"
                              checked={task.completed}
                              onChange={() => onToggleTask(task.id)}
                            />
                            {isEditing ? (
                              <form
                                className="roadmap-item__edit-form"
                                onSubmit={e => {
                                  e.preventDefault();
                                  onUpdateTaskTitle(task.id, editDraft);
                                  setEditingId(null);
                                }}
                              >
                                <input
                                  type="text"
                                  className="text-input"
                                  value={editDraft}
                                  autoFocus
                                  onChange={e => setEditDraft(e.target.value)}
                                  onBlur={() => {
                                    onUpdateTaskTitle(task.id, editDraft);
                                    setEditingId(null);
                                  }}
                                />
                              </form>
                            ) : (
                              <label htmlFor={`task-${task.id}`} className="roadmap-item__copy">
                                <span className="roadmap-item__meta">
                                  <span className="tag-chip">{CATEGORY_LABELS[task.category]}</span>
                                  <span className="roadmap-item__milestone">{task.milestone}</span>
                                </span>
                                <span className="roadmap-item__title">{task.title}</span>
                              </label>
                            )}
                          </div>

                          <div className="roadmap-item__actions">
                            {task.sourceId && <button className="btn btn--quiet btn--sm" onClick={()=>onOpenGuide(task.sourceId!)}>Read guide</button>}
                            <button
                              type="button"
                              className="btn btn--quiet btn--sm"
                              onClick={() => onAskMentor(`Give me resources and steps for: ${task.title}`, 'career')}
                            >
                              Ask Assistant
                            </button>
                            <button
                              type="button"
                              className="btn btn--quiet btn--sm"
                              title="Save to Workspace"
                              onClick={() =>
                                onSaveTask({
                                  type: 'roadmap_task',
                                  title: task.title,
                                  content: `${ROADMAP_ROLE_LABELS[task.role]} · ${task.milestone} (${CATEGORY_LABELS[task.category]})`,
                                  category: task.category,
                                  sourcePath: task.sourceId,
                                })
                              }
                            >
                              <Icon name="bookmark" size={14} />
                            </button>
                            <button
                              type="button"
                              className="btn btn--quiet btn--sm"
                              aria-label={`Edit ${task.title}`}
                              onClick={() => {
                                setEditingId(task.id);
                                setEditDraft(task.title);
                              }}
                            >
                              <Icon name="pencil" size={14} />
                            </button>
                            {task.custom && (
                              <button
                                type="button"
                                className="btn btn--quiet btn--sm"
                                aria-label={`Delete ${task.title}`}
                                onClick={() => onDeleteTask(task.id)}
                              >
                                <Icon name="trash" size={14} />
                              </button>
                            )}
                          </div>
                        </motion.li>
                      );
                    })}
                  </ul>
                )}
              </div>
            );
          })}
        </div>
      )}
      <CareerPlanAssistantPanel key={selectedRole}
        selectedRole={selectedRole}
        profile={profile}
        onApproveTasks={(approved, sourceId) => onApprovePlanTasks(selectedRole, approved, sourceId)}
      />

      <form className="roadmap-add panel" onSubmit={handleAdd}>
        <h3 className="panel__title">Add custom roadmap task</h3>
        <div className="roadmap-add__row">
          <label className="sr-only" htmlFor="roadmapNewTitle">
            Task description
          </label>
          <input
            id="roadmapNewTitle"
            type="text"
            className="text-input roadmap-add__title"
            value={newTitle}
            minLength={2}
            maxLength={180}
            placeholder="e.g., Solve 15 SQL window-function problems on multi-table schemas"
            onChange={e => setNewTitle(e.target.value)}
          />
          <label className="sr-only" htmlFor="roadmapNewCategory">
            Task category
          </label>
          <select
            id="roadmapNewCategory"
            className="select-input"
            value={newCategory}
            onChange={e => setNewCategory(e.target.value as RoadmapCategory)}
          >
            <option value="skills">Skills</option>
            <option value="projects">Projects</option>
            <option value="interview">Interview prep</option>
          </select>
          <label className="sr-only" htmlFor="roadmapNewMilestone">
            Milestone label
          </label>
          <input
            id="roadmapNewMilestone"
            type="text"
            className="text-input roadmap-add__milestone"
            value={newMilestone}
            maxLength={60}
            placeholder="Milestone"
            onChange={e => setNewMilestone(e.target.value)}
          />
          <button type="submit" id="addRoadmapTaskBtn" className="btn btn--primary btn--sm" disabled={newTitle.trim().length < 2}>
            <Icon name="plus" size={14} />
            Add task
          </button>
        </div>
      </form>

    </EditorialStage>
  );
};
