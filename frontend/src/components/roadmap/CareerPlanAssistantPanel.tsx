import React, { useState, useEffect } from 'react';
import {
  CareerPlanResponse,
  CareerPlanSuggestedTask,
  CareerProfile,
  RoadmapRoleKey,
} from '../../types';
import { generateCareerPlan } from '../../services/mentorService';
import { ROADMAP_ROLE_LABELS } from '../../utils/storage';
import { ErrorAlert } from '../common/ErrorAlert';
import { Icon } from '../common/Icon';
import { SkeletonLines } from '../common/LoadingState';

interface CareerPlanAssistantPanelProps {
  selectedRole: RoadmapRoleKey;
  profile: CareerProfile;
  onApproveTasks: (tasks: CareerPlanSuggestedTask[], sourceId?: string) => void;
}

interface ReviewTask extends CareerPlanSuggestedTask {
  draftId: string;
  approved: boolean;
}

export const CareerPlanAssistantPanel: React.FC<CareerPlanAssistantPanelProps> = ({
  selectedRole,
  profile,
  onApproveTasks,
}) => {
  const [skillsInput, setSkillsInput] = useState(profile.currentSkills);
  const [goalsInput, setGoalsInput] = useState(profile.careerGoals);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [retryable, setRetryable] = useState(false);
  const [proposedPlan, setProposedPlan] = useState<CareerPlanResponse | null>(null);
  const [reviewTasks, setReviewTasks] = useState<ReviewTask[]>([]);

  useEffect(() => {
    setSkillsInput(prev => prev || profile.currentSkills);
    setGoalsInput(prev => prev || profile.careerGoals);
  }, [profile.currentSkills, profile.careerGoals]);

  const roleLabel = ROADMAP_ROLE_LABELS[selectedRole];

  const handleGenerate = async () => {
    if (loading) return;
    setLoading(true);
    setErrorMsg(null);
    setRetryable(false);
    try {
      const res = await generateCareerPlan({
        target_role: roleLabel,
        current_skills: skillsInput.trim(),
        career_goals: goalsInput.trim(),
        education_level: profile.educationLevel.trim(),
      });

      if (res.networkError) {
        setErrorMsg('Could not reach the assistant. Check your connection and try again.');
        setRetryable(true);
        return;
      }

      if (res.parseError) {
        setErrorMsg('The plan could not be read. Please try again.');
        setRetryable(true);
        return;
      }

      const body = res.data;
      if (!res.ok || !body || body.success === false || !Array.isArray(body.tasks)) {
        setErrorMsg(res.status === 429 ? 'Too many requests. Try again shortly.' : 'Your plan could not be generated. Please try again.');
        setRetryable(res.status === 429 || res.status === 502 || res.status === 503 || res.status === 504);
        return;
      }

      setProposedPlan(body);
      setReviewTasks(
        body.tasks.map((task, idx) => ({
          ...task,
          draftId: `plan-${Date.now()}-${idx}`,
          approved: true,
        }))
      );
    } finally {
      setLoading(false);
    }
  };

  const approvedTasks = reviewTasks.filter(t => t.approved && t.title.trim().length >= 3);

  const handleApproveSubmit = () => {
    if (approvedTasks.length === 0) return;
    const primarySource = proposedPlan?.sources?.[0]?.source_id;
    onApproveTasks(
      approvedTasks.map(({ category, milestone, title, rationale }) => ({
        category,
        milestone,
        title,
        rationale,
      })),
      primarySource
    );
    setProposedPlan(null);
    setReviewTasks([]);
  };

  return (
    <section className="panel plan-drawer" aria-labelledby="careerActionPlanHeading">
      <div className="panel__head">
        <div>
          <h3 id="careerActionPlanHeading" className="panel__title">
            AI Career Action Plan ({roleLabel})
          </h3>
          <p className="panel__sub">
            Generate structured milestones from the curated knowledge base, edit freely, and approve only what belongs in your roadmap.
          </p>
        </div>
        <button
          type="button"
          id="generateCareerPlanBtn"
          className="btn btn--primary btn--sm"
          disabled={loading}
          onClick={handleGenerate}
        >
          <Icon name="spark" size={14} />
          {loading ? 'Generating plan...' : 'Generate AI Plan'}
        </button>
      </div>

      <div className="plan-drawer__inputs">
        <div className="form-field">
          <label htmlFor="planSkillsInput">Current skills (optional)</label>
          <input
            id="planSkillsInput"
            type="text"
            className="text-input"
            maxLength={300}
            value={skillsInput}
            placeholder="e.g., SQL basics, Python pandas, Excel"
            onChange={e => setSkillsInput(e.target.value)}
          />
        </div>
        <div className="form-field">
          <label htmlFor="planGoalsInput">Target goals &amp; timeline (optional)</label>
          <input
            id="planGoalsInput"
            type="text"
            className="text-input"
            maxLength={400}
            value={goalsInput}
            placeholder="e.g., Summer internship prep in 8 weeks"
            onChange={e => setGoalsInput(e.target.value)}
          />
        </div>
      </div>

      {loading && <SkeletonLines count={4} />}

      <ErrorAlert
        id="planError"
        textId="planErrorText"
        retryId="planRetryBtn"
        message={errorMsg}
        retryable={retryable}
        onRetry={handleGenerate}
      />

      {proposedPlan && reviewTasks.length > 0 && (
        <div id="planReviewBox" className="plan-review">
          <div className="plan-review__head">
            <div>
              <strong>Proposed plan · {proposedPlan.target_role}</strong>
              <p className="plan-review__summary">{proposedPlan.summary}</p>
            </div>
            <span className="tag-chip">
              {proposedPlan.grounding_mode === 'knowledge_grounded' ? 'Knowledge grounded' : 'General guidance'}
            </span>
          </div>

          {proposedPlan.sources.length > 0 && (
            <div className="chat-sources" aria-label="Career plan sources">
              <span className="chat-sources__label">Curated sources:</span>
              <div className="chat-sources__list">
                {proposedPlan.sources.map(src => (
                  <span key={src.source_id} className="chat-source-pill">
                    {src.title}
                  </span>
                ))}
              </div>
            </div>
          )}

          <ul className="plan-review__list" aria-label="Review suggested career plan tasks">
            {reviewTasks.map(task => (
              <li key={task.draftId} className="plan-task-row">
                <input
                  id={`approve-${task.draftId}`}
                  type="checkbox"
                  checked={task.approved}
                  aria-label={`Approve ${task.title}`}
                  onChange={() =>
                    setReviewTasks(prev =>
                      prev.map(item =>
                        item.draftId === task.draftId ? { ...item, approved: !item.approved } : item
                      )
                    )
                  }
                />
                <div className="plan-task-row__body">
                  <div className="plan-task-row__meta">
                    <span className="tag-chip">{task.category}</span>
                    <span>{task.milestone}</span>
                  </div>
                  <input
                    type="text"
                    className="text-input plan-task-row__title-input"
                    value={task.title}
                    maxLength={180}
                    aria-label="Edit suggested task title"
                    onChange={e =>
                      setReviewTasks(prev =>
                        prev.map(item =>
                          item.draftId === task.draftId ? { ...item, title: e.target.value } : item
                        )
                      )
                    }
                  />
                  {task.rationale && <span className="plan-task-row__rationale">{task.rationale}</span>}
                </div>
              </li>
            ))}
          </ul>

          <div className="plan-review__actions">
            <button
              type="button"
              className="btn btn--quiet btn--sm"
              onClick={() => {
                setProposedPlan(null);
                setReviewTasks([]);
              }}
            >
              Discard proposal
            </button>
            <button
              type="button"
              id="approvePlanTasksBtn"
              className="btn btn--primary btn--sm"
              disabled={approvedTasks.length === 0}
              onClick={handleApproveSubmit}
            >
              <Icon name="check" size={14} />
              {`Add ${approvedTasks.length} Approved ${approvedTasks.length === 1 ? 'Task' : 'Tasks'}`}
            </button>
          </div>
        </div>
      )}
    </section>
  );
};
