import { useDialogFocus } from '../common/useDialogFocus';
import React, { useEffect, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  ConfirmDialogState,
  KnowledgeDocumentSummary,
  SavedItemType,
  SavedWorkspaceItem,
  SupportDomainKey,
} from '../../types';
import { fetchKnowledgeCatalog } from '../../services/mentorService';
import { Icon } from '../common/Icon';
import { GuideReader } from './GuideReader';
import { SkeletonLines } from '../common/LoadingState';
import { EDITORIAL_EASE, EditorialStage } from '../common/MotionPrimitives';

interface ResourcesViewProps {
  requestedGuide: string | null;
  onGuideOpened: () => void;
  visible: boolean;
  savedItems: SavedWorkspaceItem[];
  onSaveItem: (item: Omit<SavedWorkspaceItem, 'id' | 'savedAt'>) => void;
  onDeleteSavedItem: (id: string) => void;
  onClearSavedItems: () => void;
  onAskMentor: (prompt: string, category: SupportDomainKey) => void;
  onRequestConfirm: (dialog: ConfirmDialogState) => void;
}

export const ResourcesView: React.FC<ResourcesViewProps> = ({
  visible, requestedGuide, onGuideOpened,
  savedItems,
  onSaveItem,
  onDeleteSavedItem,
  onClearSavedItems,
  onAskMentor,
  onRequestConfirm,
}) => {
  const [subTab, setSubTab] = useState<'guides' | 'saved'>('guides');
  const [guides, setGuides] = useState<KnowledgeDocumentSummary[]>([]);
  const [loadingGuides, setLoadingGuides] = useState(false);
  const [guidesLoadedOnce, setGuidesLoadedOnce] = useState(false);
  const [guideError, setGuideError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [guideCategory, setGuideCategory] = useState<string>('all');
  const [savedFilter, setSavedFilter] = useState<SavedItemType | 'all'>('all');
  const [inspectedGuide, setInspectedGuide] = useState<KnowledgeDocumentSummary | null>(null);

  const dialogRef = useDialogFocus(Boolean(inspectedGuide), () => setInspectedGuide(null));
  useEffect(() => {
    if (!visible || guidesLoadedOnce) return;
    let active = true;
    const load = async () => {
      setLoadingGuides(true);
      setGuideError(null);
      const res = await fetchKnowledgeCatalog();
      if (!active) return;
      setLoadingGuides(false);
      setGuidesLoadedOnce(true);
      if (res.ok && res.data && Array.isArray(res.data.documents)) {
        setGuides(res.data.documents);
      } else {
        setGuideError('Curated guides catalog is unavailable right now.');
      }
    };
    load();
    return () => {
      active = false;
    };
  }, [visible, guidesLoadedOnce]);

  useEffect(() => {
    if (!visible || !requestedGuide || !guidesLoadedOnce || guideError) return;
    const guide = guides.find(item => item.source_path === requestedGuide || item.source_id === requestedGuide);
    setSubTab('guides');
    if (guide) setInspectedGuide(guide);
    else setSearchQuery(requestedGuide);
    onGuideOpened();
  }, [visible,requestedGuide,guidesLoadedOnce,guideError,guides,onGuideOpened]);

  const query = searchQuery.trim().toLowerCase();

  const filteredGuides = guides.filter(g => {
    if (guideCategory !== 'all' && g.category !== guideCategory) return false;
    if (!query) return true;
    return (
      g.title.toLowerCase().includes(query) ||
      g.category.toLowerCase().includes(query) ||
      g.summary.toLowerCase().includes(query)
    );
  });

  const filteredSaved = savedItems.filter(item => {
    if (savedFilter !== 'all' && item.type !== savedFilter) return false;
    if (!query) return true;
    return (
      item.title.toLowerCase().includes(query) ||
      item.content.toLowerCase().includes(query) ||
      item.category.toLowerCase().includes(query)
    );
  });

  return (
    <EditorialStage
      id="resources-section"
      className="view view--resources"
      dataView="resources"
      ariaLabelledBy="resourcesHeading"
      visible={visible}
    >
      <header className="view-header">
        <div>
          
          <h2 id="resourcesHeading" className="view-header__title">
            Resource library
          </h2>
          <p className="view-header__sub">
            Read the guides behind the assistant’s answers and keep the ones you want to revisit.
          </p>
        </div>

        <div className="segmented" role="tablist" aria-label="Resources sections">
          <button
            type="button"
            role="tab"
            aria-selected={subTab === 'guides'}
            className={`segmented__btn ${subTab === 'guides' ? 'is-active' : ''}`}
            onClick={() => setSubTab('guides')}
          >
            Curated Guides ({guides.length})
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={subTab === 'saved'}
            className={`segmented__btn ${subTab === 'saved' ? 'is-active' : ''}`}
            onClick={() => setSubTab('saved')}
          >
            Saved Workspace ({savedItems.length})
          </button>
        </div>
      </header>

      <div className="resources-toolbar">
        <div className="search-box">
          <Icon name="search" size={16} />
          <input
            type="search"
            className="search-box__input"
            value={searchQuery}
            placeholder={subTab === 'guides' ? 'Search curated guides by topic...' : 'Search saved replies, guides, tasks...'}
            aria-label="Search resources"
            onChange={e => setSearchQuery(e.target.value)}
          />
        </div>

        {subTab === 'guides' && (
          <div className="filter-pills">
            {([
              ['all', 'All Categories'],
              ['career_paths', 'Career Paths'],
              ['skills', 'Skills'],
              ['learning', 'Learning'],
              ['interview_preparation', 'Interview Prep'],
            ] as const).map(([catKey, catLabel]) => (
              <button
                key={catKey}
                type="button"
                className={`filter-pill ${guideCategory === catKey ? 'is-active' : ''}`}
                onClick={() => setGuideCategory(catKey)}
              >
                {catLabel}
              </button>
            ))}
          </div>
        )}

        {subTab === 'saved' && (
          <div className="filter-pills">
            {(['all', 'mentor_reply', 'conversation', 'resource', 'roadmap_task'] as const).map(kind => (
              <button
                key={kind}
                type="button"
                className={`filter-pill ${savedFilter === kind ? 'is-active' : ''}`}
                onClick={() => setSavedFilter(kind)}
              >
                {kind === 'all'
                  ? 'All'
                  : kind === 'mentor_reply'
                    ? 'Mentor replies'
                    : kind === 'resource'
                      ? 'Guides'
                      : kind === 'conversation' ? 'Conversations' : 'Roadmap'}
              </button>
            ))}
            {savedItems.length > 0 && (
              <button
                type="button"
                className="btn btn--quiet btn--sm"
                onClick={() =>
                  onRequestConfirm({
                    title: 'Clear saved workspace?',
                    message: `Remove all ${savedItems.length} saved items from your workspace?`,
                    confirmLabel: 'Clear saved items',
                    destructive: true,
                    onConfirm: onClearSavedItems,
                  })
                }
              >
                Clear all
              </button>
            )}
          </div>
        )}
      </div>

      {subTab === 'guides' ? (
        loadingGuides ? (
          <div className="panel">
            <SkeletonLines count={5} />
          </div>
        ) : guideError ? (
          <div className="empty-state panel" role="alert">
            <Icon name="alert" size={22} />
            <h3>{guideError}</h3>
            <button
              type="button"
              className="btn btn--secondary btn--sm"
              onClick={() => setGuidesLoadedOnce(false)}
            >
              Retry loading guides
            </button>
          </div>
        ) : filteredGuides.length === 0 ? (
          <div className="empty-state panel">
            <Icon name="book" size={22} />
            <h3>No curated guides matched &ldquo;{searchQuery}&rdquo;</h3>
            <p>Try searching for SQL, Data Analyst, resume, interview, or portfolio.</p>
          </div>
        ) : (
          <div className="guides-grid">
            {filteredGuides.map(guide => (
              <article key={guide.source_id} className="guide-card panel">
                <div className="guide-card__top">
                  <span className="tag-chip">{guide.category.replace(/_/g, ' ')}</span>
                  <span className="guide-card__chunks">{guide.sections.length} sections</span>
                </div>
                <h3 className="guide-card__title">{guide.title}</h3>
                {guide.summary && <p className="guide-card__summary">{guide.summary}</p>}
                {guide.sections.length > 0 && (
                  <ul className="guide-card__sections">
                    {guide.sections.slice(0, 4).map(sec => (
                      <li key={sec}>{sec}</li>
                    ))}
                  </ul>
                )}
                <div className="guide-card__actions">
                  <button
                    type="button"
                    className="btn btn--primary btn--sm"
                    onClick={() =>
                      onAskMentor(`Summarize key takeaways and actionable next steps from: ${guide.title}`, 'career')
                    }
                  >
                    Ask Assistant
                  </button>
                  <button
                    type="button"
                    className="btn btn--secondary btn--sm"
                    onClick={() =>
                      onSaveItem({
                        type: 'resource',
                        title: guide.title,
                        content: guide.summary || guide.sections.join(' · '),
                        category: guide.category,
                        sourcePath: guide.source_path,
                      })
                    }
                  >
                    <Icon name="bookmark" size={14} />
                    {savedItems.some(item => item.type === "resource" && item.sourcePath === guide.source_path) ? "Saved" : "Save guide"}
                  </button>
                  <button
                    type="button"
                    className="btn btn--quiet btn--sm"
                    onClick={() => setInspectedGuide(guide)}
                  >
                    Read guide
                  </button>
                </div>
              </article>
            ))}
          </div>
        )
      ) : filteredSaved.length === 0 ? (
        <div className="empty-state panel">
          <Icon name="bookmark" size={24} />
          <h3>{savedItems.length === 0 ? 'Your saved workspace is empty' : 'No saved items match your filter'}</h3>
          <p>
            Save helpful replies from AI Career Assistant, curated guides, or roadmap tasks to keep them organized here.
          </p>
        </div>
      ) : (
        <div className="saved-list">
          {filteredSaved.map(item => (
            <article key={item.id} className="saved-card panel">
              <div className="saved-card__head">
                <div className="saved-card__meta">
                  <span className="tag-chip">{item.type.replace(/_/g, ' ')}</span>
                  <span className="saved-card__date">
                    {new Date(item.savedAt).toLocaleDateString()}
                  </span>
                </div>
                <button
                  type="button"
                  className="btn btn--quiet btn--sm"
                  aria-label={`Delete ${item.title}`}
                  onClick={() => onDeleteSavedItem(item.id)}
                >
                  <Icon name="trash" size={14} />
                  Delete
                </button>
              </div>
              <h3 className="saved-card__title">{item.title}</h3>
              <p className="saved-card__body">{item.content.slice(0, 420)}{item.content.length > 420 ? '…' : ''}</p>
            </article>
          ))}
        </div>
      )}

      <AnimatePresence>
        {inspectedGuide && (
          <motion.div
            className="modal-backdrop"
            role="presentation"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.15 }}
            onClick={() => setInspectedGuide(null)}
          >
            <motion.div
              className="modal-dialog modal-dialog--wide"
              ref={dialogRef} role="dialog"
              aria-modal="true"
              aria-labelledby="guideOutlineTitle"
              initial={{ opacity: 0, y: 12, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 8, scale: 0.98 }}
              transition={{ duration: 0.18, ease: EDITORIAL_EASE }}
              onClick={e => e.stopPropagation()}
            >
              <div className="panel__head">
                <div>
                  <span className="tag-chip">{inspectedGuide.category.replace(/_/g, ' ')}</span>
                  <h3 id="guideOutlineTitle" className="modal-dialog__title" style={{ marginTop: 8 }}>
                    {inspectedGuide.title}
                  </h3>
                </div>
                <button
                  type="button"
                  className="icon-btn"
                  aria-label="Close guide outline"
                  onClick={() => setInspectedGuide(null)}
                >
                  <Icon name="x" size={16} />
                </button>
              </div>
              <GuideReader id={inspectedGuide.source_id}/>
              <div className="modal-dialog__actions">
                <button
                  type="button"
                  className="btn btn--secondary btn--sm"
                  onClick={() => {
                    onSaveItem({
                      type: 'resource',
                      title: inspectedGuide.title,
                      content: inspectedGuide.summary || inspectedGuide.sections.join(' · '),
                      category: inspectedGuide.category,
                      sourcePath: inspectedGuide.source_path,
                    });
                    setInspectedGuide(null);
                  }}
                >
                  <Icon name="bookmark" size={14} />
                  Save guide
                </button>
                <button
                  type="button"
                  className="btn btn--primary btn--sm"
                  onClick={() => {
                    const title = inspectedGuide.title;
                    setInspectedGuide(null);
                    onAskMentor(`Summarize key takeaways and next steps from: ${title}`, 'career');
                  }}
                >
                  Ask Assistant
                </button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </EditorialStage>
  );
};
