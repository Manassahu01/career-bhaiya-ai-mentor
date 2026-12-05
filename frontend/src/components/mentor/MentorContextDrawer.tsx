import React from 'react';
import {
  CareerProfile,
  ChatMessageItem,
  MentorStatusResponse,
  RoadmapTask,
  WorkspaceView,
} from '../../types';
import { Icon } from '../common/Icon';
import { safeMarkdownUrl } from '../../utils/markdown';

interface MentorContextDrawerProps {
  open: boolean;
  onClose: () => void;
  messages: ChatMessageItem[];
  mentorStatus?: MentorStatusResponse | null;
  profile: CareerProfile;
  nextRoadmapTasks: RoadmapTask[];
  onSelectPrompt: (prompt: string) => void;
  onSelectView: (view: WorkspaceView) => void;
}

export const MentorContextDrawer: React.FC<MentorContextDrawerProps> = ({
  open,
  onClose,
  messages,
  mentorStatus,
  profile,
  nextRoadmapTasks,
  onSelectPrompt,
  onSelectView,
}) => {
  if (!open) return null;

  const latestGrounded = messages.at(-1)?.role === 'model' ? messages.at(-1) : undefined;
  const sources = latestGrounded?.sources ?? [];
  const webSources = latestGrounded?.webSources ?? [];

  return (
    <>
      <div className="mentor-context-backdrop" onClick={onClose} aria-hidden="true" />
      <aside className="mentor__context" aria-label="Assistant sources and context">
        <div className="mentor__context-head">
          <h3>Sources &amp; Context</h3>
          <button type="button" className="icon-btn" aria-label="Close context panel" onClick={onClose}>
            <Icon name="x" size={15} />
          </button>
        </div>

        <div className="mentor__context-section">
          <h4>Active web sources</h4>
          {webSources.length === 0 ? (
            <p className="mentor__context-empty">
              No live sources are attached to this turn. Check time-sensitive details independently.
            </p>
          ) : (
            <ul className="context-source-list">
              {webSources.map(src => {
                const href = safeMarkdownUrl(src.url || src.source_path);
                const citationNum = src.citation_index ?? '•';
                return (
                  <li key={src.source_id} className="context-source-item">
                    <div className="context-source-item__top">
                      {href ? (
                        <a
                          href={href}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="context-source-item__title context-source-item__link"
                        >
                          [{citationNum}] {src.title}
                        </a>
                      ) : (
                        <span className="context-source-item__title">[{citationNum}] {src.title}</span>
                      )}
                    </div>
                    <span className="context-source-item__meta">
                      {src.domain || 'Web source'}
                      {src.published_date ? ` · ${src.published_date}` : ''}
                    </span>
                    {src.excerpt && <p className="context-source-item__excerpt">{src.excerpt}</p>}
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        <div className="mentor__context-section">
          <h4>Curated knowledge guides</h4>
          {sources.length === 0 ? (
            <p className="mentor__context-empty">
              No curated sources matched the latest message yet. Grounded answers list exact retrieved guides here.
            </p>
          ) : (
            <ul className="context-source-list">
              {sources.map(src => (
                <li key={src.source_id} className="context-source-item">
                  <div className="context-source-item__top">
                    <span className="context-source-item__title">{src.title}</span>
                    {typeof src.score === 'number' && (
                      <span className="context-source-item__score">Match {src.score.toFixed(2)}</span>
                    )}
                  </div>
                  <span className="context-source-item__meta">
                    {src.category.replace(/_/g, ' ')}
                    {src.section ? ` · ${src.section}` : ''}
                  </span>
                  {src.excerpt && <p className="context-source-item__excerpt">{src.excerpt}</p>}
                </li>
              ))}
            </ul>
          )}
        </div>

        {mentorStatus && (
          <div className="mentor__context-section">
            <h4>Workspace status</h4>
            <div className="context-provider-list">
              <div className="context-provider-row">
                <span>AI Assistant</span>
                <span
                  className={`context-state-dot context-state-dot--${
                    mentorStatus.assistant_ready || mentorStatus.api_key_configured ? 'ready' : 'not_configured'
                  }`}
                >
                  {mentorStatus.assistant_ready || mentorStatus.api_key_configured ? 'Ready' : 'Setup required'}
                </span>
              </div>
              <div className="context-provider-row">
                <span>Curated knowledge</span>
                <span className={`context-state-dot context-state-dot--${mentorStatus.knowledge_index_loaded ? 'ready' : 'not_configured'}`}>
                  {mentorStatus.knowledge_index_loaded
                    ? `${mentorStatus.knowledge_document_count} guides indexed`
                    : 'Not indexed'}
                </span>
              </div>
              <div className="context-provider-row">
                <span>Live web search</span>
                <span className={`context-state-dot context-state-dot--${mentorStatus.web_search_available ? 'ready' : 'not_configured'}`}>
                  {mentorStatus.web_search_available ? 'Ready' : 'Optional'}
                </span>
              </div>
            </div>
          </div>
        )}

        <div className="mentor__context-section">
          <h4>Career profile consent</h4>
          {profile.shareWithMentor && (profile.targetRole || profile.educationLevel || profile.currentSkills) ? (
            <div className="context-profile-box context-profile-box--active">
              <span>Sharing opt-in profile ({profile.targetRole || profile.educationLevel || 'goals set'}).</span>
              <button type="button" className="btn btn--quiet btn--sm" onClick={() => onSelectView('settings')}>
                Manage
              </button>
            </div>
          ) : (
            <div className="context-profile-box">
              <span>Profile sharing is off. Predictor inputs are never shared automatically.</span>
              <button type="button" className="btn btn--quiet btn--sm" onClick={() => onSelectView('settings')}>
                Settings
              </button>
            </div>
          )}
        </div>

        {nextRoadmapTasks.length > 0 && (
          <div className="mentor__context-section">
            <h4>Actionable next steps</h4>
            <div className="context-followups">
              {nextRoadmapTasks.slice(0, 3).map(task => (
                <button
                  key={task.id}
                  type="button"
                  className="context-followup-btn"
                  onClick={() => {
                    onSelectPrompt(`Give me a concrete step-by-step action plan for: ${task.title}`);
                    onClose();
                  }}
                >
                  <Icon name="arrowRight" size={13} />
                  <span>{task.title}</span>
                </button>
              ))}
            </div>
          </div>
        )}
      </aside>
    </>
  );
};
