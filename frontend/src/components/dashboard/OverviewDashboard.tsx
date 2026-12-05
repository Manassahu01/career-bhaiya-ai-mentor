import React from 'react';
import { motion } from 'framer-motion';
import {
  ActivityEntry,
  CareerProfile,
  MentorStatusResponse,
  RoadmapTask,
  ServiceStatusState,
  SupportDomainKey,
  WorkspaceView,
} from '../../types';
import { Icon, IconName } from '../common/Icon';
import { AnimatedProgressBar, EditorialStage } from '../common/MotionPrimitives';
import { DomainCompass } from '../explore/DomainCompass';
import { SummitArtwork } from './SummitArtwork';

interface OverviewDashboardProps {
  visible: boolean;
  profile: CareerProfile;
  selectedRoleTitle: string;
  roleTasks: RoadmapTask[];
  completedCount: number;
  completionPct: number;
  savedCount: number;
  conversationCount: number;
  activity: ActivityEntry[];
  statusState: ServiceStatusState;
  statusText: string;
  mentorStatus: MentorStatusResponse | null;
  onSelectView: (view: WorkspaceView) => void;
  onToggleTask: (id: string) => void;
  onLaunchPrompt: (prompt: string, category: SupportDomainKey) => void;
}

const destinations: { view: WorkspaceView; title: string; text: string; icon: IconName }[] = [
  {
    view: 'explore',
    title: 'Explore careers',
    text: 'Find a role that fits your strengths.',
    icon: 'compass',
  },
  { view: 'roadmap', title: 'Learning roadmap', text: 'Turn your goals into milestones.', icon: 'map' },
  { view: 'resources', title: 'Resource library', text: 'Read guides and build your skills.', icon: 'book' },
];

export function OverviewDashboard({
  visible,
  profile,
  selectedRoleTitle,
  roleTasks,
  completedCount,
  completionPct,
  activity,
  savedCount,
  conversationCount,
  onSelectView,
  onToggleTask,
  onLaunchPrompt,
}: OverviewDashboardProps) {
  const nextTask = roleTasks.find((task) => !task.completed);
  const date = new Intl.DateTimeFormat(undefined, { weekday: 'long', month: 'short', day: 'numeric' }).format(
    new Date(),
  );
  return (
    <EditorialStage
      id="explore-section"
      className="view desk"
      dataView="overview"
      ariaLabelledBy="hero-h"
      visible={visible}
    >
      <div className="desk-heading">
        <h2>Workspace overview</h2>
        <time dateTime={new Date().toLocaleDateString('en-CA')}>
          <Icon name="calendar" size={15} />
          {date}
        </time>
      </div>
      <header className="field-cover">
        <div className="cover-copy">
          <span className="cover-caption">
            <i aria-hidden="true" /> The career field guide
          </span>
          <h2 id="hero-h">
            Your next chapter <em>starts here.</em>
          </h2>
          <p>Explore careers, build real skills, and turn your ambitions into a practical plan.</p>
          <button id="openMentorBtn" className="cover-action" onClick={() => onSelectView('mentor')}>
            <Icon name="message" size={17} /> Ask the assistant <Icon name="arrowRight" size={16} />
          </button>
        </div>
        <div className="cover-art">
          <SummitArtwork />
        </div>
      </header>
      <section aria-labelledby="tools-h">
        <div className="desk-section-heading">
          <h3 id="tools-h">Your career toolkit</h3>
        </div>
        <div className="desk-tools">
          {destinations.map((item) => (
            <button
              className={'desk-tool tool-' + item.view}
              key={item.view}
              onClick={() => onSelectView(item.view)}
            >
              <div className="tool-icons">
                <span>
                  <Icon name={item.icon} size={24} />
                </span>
                <Icon name="arrowUpRight" size={17} />
              </div>
              <strong>{item.title}</strong>
              <span>{item.text}</span>
            </button>
          ))}
        </div>
      </section>
      <div className="desk-columns">
        <motion.section
          initial={false}
          whileInView={{ opacity: 1 }}
          viewport={{ once: true }}
          className="desk-panel kpi-strip"
        >
          <div className="desk-panel-head">
            <span className="desk-meta">
              <Icon name="map" size={15} /> Learning focus
            </span>
            <button onClick={() => onSelectView('roadmap')} aria-label="Open learning roadmap">
              <Icon name="arrowUpRight" size={17} />
            </button>
          </div>
          <h3>{selectedRoleTitle}</h3>
          <p>
            {completedCount} of {roleTasks.length} milestones completed <strong>{completionPct}%</strong>
          </p>
          <AnimatedProgressBar percent={completionPct} label="Roadmap completion" />
          {nextTask ? (
            <label className="desk-next">
              <input type="checkbox" checked={false} onChange={() => onToggleTask(nextTask.id)} />
              <span>
                <small>Next milestone</small>
                {nextTask.title}
              </span>
            </label>
          ) : (
            <button className="btn btn--quiet" onClick={() => onSelectView('roadmap')}>
              Review your milestones <Icon name="arrowRight" size={15} />
            </button>
          )}
        </motion.section>
        <section className="desk-panel">
          <div className="desk-panel-head">
            <span className="desk-meta">
              <Icon name="bookmark" size={15} /> Workspace notebook
            </span>
            <button onClick={() => onSelectView('saved')} aria-label="Open saved workspace">
              <Icon name="arrowUpRight" size={17} />
            </button>
          </div>
          <h3>{profile.targetRole || 'Your collection'}</h3>
          <div className="notebook-links">
            <button onClick={() => onSelectView('saved')}>
              Saved items{' '}
              <span>
                {savedCount} <Icon name="chevronRight" size={14} />
              </span>
            </button>
            <button onClick={() => onSelectView('mentor')}>
              Conversations{' '}
              <span>
                {conversationCount} <Icon name="chevronRight" size={14} />
              </span>
            </button>
          </div>
          {activity[0] && <p className="desk-last">Last activity · {activity[0].title}</p>}
        </section>
      </div>
      <DomainCompass onLaunchPrompt={onLaunchPrompt} />
    </EditorialStage>
  );
}
