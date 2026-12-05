import React, { useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { RoadmapRoleKey, SupportDomainKey, WorkspaceView } from '../../types';
import { Icon } from '../common/Icon';
import { EDITORIAL_EASE, EditorialStage } from '../common/MotionPrimitives';

interface CareerPathCard {
  id: string;
  track: 'software' | 'data' | 'product' | 'business';
  title: string;
  tag: string;
  overview: string;
  dailyWork: string;
  prerequisites: string;
  coreSkills: string[];
  proofProject: string;
  interviewTopics: string;
  degreeFit: string;
  roadmapRole?: RoadmapRoleKey;
  prompt: string;
}

const CAREER_PATH_CARDS: CareerPathCard[] = [
  {
    id: 'career-sde',
    track: 'software',
    title: 'Software / Full-Stack Engineer',
    tag: 'Engineering & Systems',
    overview: 'Build web applications, REST APIs, relational data models, and reliable backend services.',
    dailyWork: 'Designing API contracts, implementing UI & server features, writing automated tests, debugging regressions.',
    prerequisites: 'Comfort with one programming language (Python, TypeScript, Java, or C++), Git basics, and core web HTTP.',
    coreSkills: ['Python / TypeScript', 'SQL & REST APIs', 'Git & Testing', 'DSA Foundations'],
    proofProject: 'Full-stack student app with SQLite/PostgreSQL persistence, auth, automated tests, and deployment docs.',
    interviewTopics: 'Arrays/hash maps, recursion/trees, SQL joins, API error handling, and project architecture walkthroughs.',
    degreeFit: 'Open to BTech, BCA, MCA, BSc CS, and structured builders from non-CS backgrounds.',
    roadmapRole: 'software_engineer',
    prompt: 'Create a 10-week Software Engineering & full-stack learning plan with one portfolio project.',
  },
  {
    id: 'career-cloud',
    track: 'software',
    title: 'Cloud & DevOps Associate',
    tag: 'Infrastructure',
    overview: 'Automate builds, containerize web services, manage CI/CD pipelines, and verify service health.',
    dailyWork: 'Multi-stage Dockerfiles, Linux troubleshooting, GitHub Actions CI, logs, health probes, and dependency pinning.',
    prerequisites: 'Basic command-line fluency, HTTP request lifecycle understanding, and Git workflow fundamentals.',
    coreSkills: ['Linux & Shell', 'Docker', 'CI/CD Workflows', 'Networking & HTTP'],
    proofProject: 'Containerized FastAPI + React service running non-root with pinned constraints, health checks, and CI suite.',
    interviewTopics: 'Linux process/port diagnostics, Docker layering, status codes, CORS, and build vs. runtime boundaries.',
    degreeFit: 'Great fit for students who enjoy systems troubleshooting, automation scripts, and infrastructure.',
    roadmapRole: 'software_engineer',
    prompt: 'What Linux, Docker, and CI/CD fundamentals should a college student learn first?',
  },
  {
    id: 'career-da',
    track: 'data',
    title: 'Data & Business Intelligence Analyst',
    tag: 'Most Accessible Data Entry',
    overview: 'Turn raw operational tables into accurate SQL queries, KPI dashboards, and decision memos.',
    dailyWork: 'Writing SQL aggregations/CTEs, cleaning datasets in pandas/Excel, investigating funnel or cohort shifts.',
    prerequisites: 'Spreadsheet comfort, descriptive statistics (mean, median, variance, proportions), and structured thinking.',
    coreSkills: ['SQL Window Functions', 'Excel & BI Dashboards', 'Python / pandas', 'Metrics & Storytelling'],
    proofProject: 'Cohort retention & metric teardown on an imperfect dataset paired with an executive dashboard.',
    interviewTopics: 'SQL JOINs/GROUP BY/window functions, KPI metric trees, data cleaning edge cases, and business cases.',
    degreeFit: 'Welcomes BCom, BBA, Economics, BSc, BCA, BTech, and MBA students alike.',
    roadmapRole: 'data_analyst',
    prompt: 'Build a realistic Data Analyst starter roadmap focusing on SQL, pandas, and one strong project.',
  },
  {
    id: 'career-genai',
    track: 'data',
    title: 'Applied AI / ML Engineer',
    tag: 'AI Systems',
    overview: 'Combine classical ML evaluation or semantic RAG retrieval pipelines with resilient backend engineering.',
    dailyWork: 'Chunking & vector indexing, retrieval thresholding, calibration checks, timeout/failover orchestration.',
    prerequisites: 'Solid Python, probability & linear algebra intuition, REST APIs, and basic scikit-learn workflows.',
    coreSkills: ['Python & scikit-learn', 'Vector Search / RAG', 'FastAPI & Evaluation', 'Prompt Hygiene'],
    proofProject: 'Evaluated semantic RAG assistant or calibrated ML API deployed cleanly with failure-mode tests.',
    interviewTopics: 'Precision/recall/ROC-AUC, overfitting & leakage, chunking trade-offs, embedding similarity, and eval metrics.',
    degreeFit: 'Strongest with steady Python, statistics, and backend fundamentals in place.',
    roadmapRole: 'ml_engineer',
    prompt: 'How can a student build a production-quality RAG and ML portfolio project without GPU clusters?',
  },
  {
    id: 'career-pm',
    track: 'product',
    title: 'Associate Product Manager / Analyst',
    tag: 'Product & Strategy',
    overview: 'Frame user problems, prioritize engineering scope, define measurable funnels, and iterate from feedback.',
    dailyWork: 'Writing crisp PRDs, diagnosing drop-offs, interviewing students/users, aligning design & development.',
    prerequisites: 'Clear structured writing, user empathy, spreadsheet/SQL literacy, and curiosity about software workflows.',
    coreSkills: ['Problem Framing', 'Product Metrics & SQL', 'Wireframing', 'Clear Writing'],
    proofProject: 'Two product teardown memos proposing concrete onboarding or activation improvements with trade-offs.',
    interviewTopics: 'Product sense design prompts, root-cause metric drops, prioritization frameworks, and estimation.',
    degreeFit: 'Great interdisciplinary option blending engineering empathy, design thinking, and business sense.',
    roadmapRole: 'data_analyst',
    prompt: 'How do students prepare for Associate Product Manager or Product Analyst internships?',
  },
  {
    id: 'career-ux',
    track: 'product',
    title: 'UI/UX Product Designer',
    tag: 'Design & Research',
    overview: 'Craft accessible, intuitive user flows and reusable design systems backed by real usability feedback.',
    dailyWork: 'User interviews, information architecture, Figma component libraries, responsive & contrast audits.',
    prerequisites: 'Visual curiosity, basic design principles (hierarchy, contrast, spacing), and willingness to test iterations.',
    coreSkills: ['Figma Components', 'User Flows & IA', 'Accessibility (WCAG)', 'Usability Testing'],
    proofProject: 'End-to-end redesign case study documenting assumptions, sketches, user tests, and final fixes.',
    interviewTopics: 'Design critique walkthroughs, explaining research trade-offs, edge/empty states, and responsive constraints.',
    degreeFit: 'Open across design, humanities, CS, and interdisciplinary degrees.',
    prompt: 'What makes a student UI/UX portfolio stand out beyond polished mockups?',
  },
  {
    id: 'career-ba',
    track: 'business',
    title: 'Business Operations & Tech Consulting',
    tag: 'Non-Coding Tech',
    overview: 'Bridge technical tooling and stakeholder operations through process mapping, reporting, and automation.',
    dailyWork: 'Mapping operational bottlenecks, spreadsheet/SQL audits, presenting recommendations, rollout coordination.',
    prerequisites: 'Spreadsheet fluency, clear verbal and written synthesis, and basic comfort reading technical documentation.',
    coreSkills: ['Structured Communication', 'Spreadsheet Modeling', 'SQL Basics', 'Workflow Automation'],
    proofProject: 'Campus event/operations efficiency audit with clear bottleneck analysis and reporting template.',
    interviewTopics: 'Structured case breakdowns, stakeholder communication scenarios, and root-cause operational questions.',
    degreeFit: 'Ideal for BBA, BCom, Economics, Arts, and non-CS graduates entering technology teams.',
    roadmapRole: 'data_analyst',
    prompt: 'What tech and analytics roles fit BBA or BCom students best without pure SWE coding?',
  },
];

interface ExploreCareersViewProps {
  visible: boolean;
  onAskAssistant: (prompt: string, category: SupportDomainKey) => void;
  onAdoptRoadmap: (role: RoadmapRoleKey) => void;
  onSelectView: (view: WorkspaceView) => void;
}

export const ExploreCareersView: React.FC<ExploreCareersViewProps> = ({
  visible,
  onAskAssistant,
  onAdoptRoadmap,
  onSelectView,
}) => {
  const [selectedTrack, setSelectedTrack] = useState<'all' | CareerPathCard['track']>('all');
  const [search, setSearch] = useState('');
  const [compareIds, setCompareIds] = useState<string[]>([]);

  const q = search.trim().toLowerCase();
  const visibleCards = CAREER_PATH_CARDS.filter(card => {
    if (selectedTrack !== 'all' && card.track !== selectedTrack) return false;
    if (!q) return true;
    return (
      card.title.toLowerCase().includes(q) ||
      card.overview.toLowerCase().includes(q) ||
      card.prerequisites.toLowerCase().includes(q) ||
      card.interviewTopics.toLowerCase().includes(q) ||
      card.coreSkills.some(s => s.toLowerCase().includes(q)) ||
      card.degreeFit.toLowerCase().includes(q)
    );
  });

  const toggleCompare = (id: string) => {
    setCompareIds(prev => {
      if (prev.includes(id)) return prev.filter(x => x !== id);
      if (prev.length >= 2) return [prev[1], id];
      return [...prev, id];
    });
  };

  const comparedRoles = compareIds
    .map(id => CAREER_PATH_CARDS.find(c => c.id === id))
    .filter((c): c is CareerPathCard => Boolean(c));

  return (
    <EditorialStage
      id="explore-careers-section"
      className="view view--explore"
      dataView="explore"
      ariaLabelledBy="exploreCareersHeading"
      visible={visible}
    >
      <header className="view-header">
        <div>
          
          <h2 id="exploreCareersHeading" className="view-header__title">
            Career atlas
          </h2>
          <p className="view-header__sub">
            Browse the editorial role guides. Compare two paths to see how their work, skills, and projects differ.
          </p>
        </div>

        <button type="button" className="btn btn--secondary btn--sm" onClick={() => onSelectView('mentor')}>
          <Icon name="message" size={14} />
          Ask for personalized path help
        </button>
      </header>

      <div className="roadmap-toolbar">
        <div className="segmented" role="tablist" aria-label="Filter career tracks">
          {([
            ['all', 'All Tracks'],
            ['software', 'Software & Cloud'],
            ['data', 'Data & AI'],
            ['product', 'Product & Design'],
            ['business', 'Non-Coding Tech'],
          ] as const).map(([key, label]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={selectedTrack === key}
              className={`segmented__btn ${selectedTrack === key ? 'is-active' : ''}`}
              onClick={() => setSelectedTrack(key)}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="search-box">
          <Icon name="search" size={16} />
          <input
            type="search"
            className="search-box__input"
            placeholder="Search roles, prerequisites, skills, or degrees..."
            value={search}
            onChange={e => setSearch(e.target.value)}
            aria-label="Filter career paths"
          />
        </div>
      </div>

      <AnimatePresence>
        {comparedRoles.length > 0 && (
          <motion.section
            className="compare-tray panel"
            aria-label="Side-by-side role comparison"
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.2, ease: EDITORIAL_EASE }}
          >
            <div className="panel__head">
              <div>
                <h3 className="panel__title">
                  <Icon name="columns" size={15} /> Role Comparison ({comparedRoles.length}/2)
                </h3>
                <p className="panel__sub">
                  {comparedRoles.length < 2
                    ? 'Pick one more role card below to compare prerequisites, daily work, and interview focus.'
                    : `Comparing ${comparedRoles[0].title} vs ${comparedRoles[1].title}`}
                </p>
              </div>
              <button type="button" className="btn btn--quiet btn--sm" onClick={() => setCompareIds([])}>
                Clear compare
              </button>
            </div>

            {comparedRoles.length === 2 && (
              <div className="compare-table-wrap">
                <table className="compare-table">
                  <thead>
                    <tr>
                      <th>Dimension</th>
                      <th>{comparedRoles[0].title}</th>
                      <th>{comparedRoles[1].title}</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <th>Prerequisites</th>
                      <td>{comparedRoles[0].prerequisites}</td>
                      <td>{comparedRoles[1].prerequisites}</td>
                    </tr>
                    <tr>
                      <th>Daily work</th>
                      <td>{comparedRoles[0].dailyWork}</td>
                      <td>{comparedRoles[1].dailyWork}</td>
                    </tr>
                    <tr>
                      <th>Core skills</th>
                      <td>{comparedRoles[0].coreSkills.join(', ')}</td>
                      <td>{comparedRoles[1].coreSkills.join(', ')}</td>
                    </tr>
                    <tr>
                      <th>Proof project</th>
                      <td>{comparedRoles[0].proofProject}</td>
                      <td>{comparedRoles[1].proofProject}</td>
                    </tr>
                    <tr>
                      <th>Interview focus</th>
                      <td>{comparedRoles[0].interviewTopics}</td>
                      <td>{comparedRoles[1].interviewTopics}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            )}
          </motion.section>
        )}
      </AnimatePresence>

      {visibleCards.length === 0 ? (
        <div className="empty-state panel">
          <Icon name="compass" size={24} />
          <h3>No career roles match &ldquo;{search}&rdquo;</h3>
          <p>Try searching for SQL, design, backend, non-coding, or reset the track filter.</p>
          <button
            type="button"
            className="btn btn--secondary btn--sm"
            onClick={() => {
              setSelectedTrack('all');
              setSearch('');
            }}
          >
            Reset filters
          </button>
        </div>
      ) : (
        <div className="explore-cards-grid">
          {visibleCards.map((card, idx) => {
            const isCompared = compareIds.includes(card.id);
            return (
              <motion.article
                key={card.id}
                className={`explore-card ${isCompared ? 'is-compared' : ''}`}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.22, delay: Math.min(idx * 0.03, 0.18), ease: EDITORIAL_EASE }}
              >
                <div className="explore-card__head">
                  <div className="explore-card__meta-row">
                    <Icon name={card.track === 'data' ? 'activity' : card.track === 'product' ? 'pencil' : card.track === 'business' ? 'briefcase' : 'layers'} size={22} />
                    <span className="explore-card__tag">{card.tag}</span>
                  </div>
                  <h3 className="explore-card__title">{card.title}</h3>
                </div>
                <p className="explore-card__overview">{card.overview}</p>

                <details className="career-details"><summary>Role field notes</summary><dl className="explore-card__specs">
                  <div className="explore-card__detail">
                    <dt>Prerequisites</dt>
                    <dd>{card.prerequisites}</dd>
                  </div>
                  <div className="explore-card__detail">
                    <dt>Day-to-day</dt>
                    <dd>{card.dailyWork}</dd>
                  </div>
                  <div className="explore-card__detail">
                    <dt>Proof project</dt>
                    <dd>{card.proofProject}</dd>
                  </div>
                  <div className="explore-card__detail">
                    <dt>Interview focus</dt>
                    <dd>{card.interviewTopics}</dd>
                  </div>
                  <div className="explore-card__detail">
                    <dt>Background fit</dt>
                    <dd>{card.degreeFit}</dd>
                  </div>
                </dl>
                  <p>Related paths · {CAREER_PATH_CARDS.filter(role => role.id !== card.id && role.track === card.track).map(role => role.title).join(', ') || 'Explore adjacent tracks above'}</p>
                  <a href={card.track === 'data' ? 'https://www.postgresql.org/docs/current/tutorial.html' : card.track === 'software' ? 'https://developer.mozilla.org/en-US/docs/Learn_web_development' : 'https://carbondesignsystem.com/'} target="_blank" rel="noopener noreferrer">Read the {card.track === 'data' ? 'PostgreSQL tutorial' : card.track === 'software' ? 'MDN learning guide' : 'Carbon design guide'} ↗</a>
                </details>

                <div className="domain-topics" aria-label="Core skills">
                  {card.coreSkills.map(skill => (
                    <span key={skill} className="tag-chip">
                      {skill}
                    </span>
                  ))}
                </div>

                <div className="explore-card__actions">
                  <button
                    type="button"
                    className="btn btn--primary btn--sm"
                    onClick={() => onAskAssistant(card.prompt, 'career')}
                  >
                    Ask Assistant
                  </button>
                  {card.roadmapRole && (
                    <button
                      type="button"
                      className="btn btn--secondary btn--sm"
                      onClick={() => onAdoptRoadmap(card.roadmapRole!)}
                    >
                      Open in Roadmap
                    </button>
                  )}
                  <button
                    type="button"
                    className={`btn btn--quiet btn--sm ${isCompared ? 'is-active' : ''}`}
                    aria-pressed={isCompared}
                    onClick={() => toggleCompare(card.id)}
                  >
                    <Icon name={isCompared ? 'check' : 'columns'} size={13} />
                    {isCompared ? 'Comparing' : 'Compare'}
                  </button>
                </div>
              </motion.article>
            );
          })}
        </div>
      )}
    </EditorialStage>
  );
};
