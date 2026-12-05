import { useClipboard } from '../common/useClipboard';
import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { ConfirmDialogState, SavedItemType, SavedWorkspaceItem, SupportDomainKey, WorkspaceView } from '../../types';
import { Icon } from '../common/Icon';
import { EDITORIAL_EASE, EditorialStage } from '../common/MotionPrimitives';
import { MarkdownRenderer } from '../common/MarkdownRenderer';

interface SavedWorkspaceViewProps {
  onOpenGuide:(source:string) => void;
  visible: boolean;
  savedItems: SavedWorkspaceItem[];
  onDeleteSavedItem: (id: string) => void;
  onClearSavedItems: () => void;
  onAskAssistant: (prompt: string, category: SupportDomainKey) => void;
  onSelectView: (view: WorkspaceView) => void;
  onRequestConfirm: (dialog: ConfirmDialogState) => void;
}

export const SavedWorkspaceView: React.FC<SavedWorkspaceViewProps> = ({
  visible, onOpenGuide,
  savedItems,
  onDeleteSavedItem,
  onClearSavedItems,
  onAskAssistant,
  onSelectView,
  onRequestConfirm,
}) => {
  const [filterType, setFilterType] = useState<SavedItemType | 'all'>('all');
  const [search, setSearch] = useState('');
  const {copiedId,copy,copyError} = useClipboard();

  const q = search.trim().toLowerCase();
  const filtered = savedItems.filter(item => {
    if (filterType !== 'all' && item.type !== filterType) return false;
    if (!q) return true;
    return (
      item.title.toLowerCase().includes(q) ||
      item.content.toLowerCase().includes(q) ||
      item.category.toLowerCase().includes(q)
    );
  });

  return (
    <EditorialStage
      id="saved-workspace-section"
      className="view view--saved"
      dataView="saved"
      ariaLabelledBy="savedHeading"
      visible={visible}
    >
      <header className="view-header">
        <div>
          
          <h2 id="savedHeading" className="view-header__title">
            Saved workspace
          </h2>
          <p className="view-header__sub">
            Revisit AI Career Assistant insights, bookmarked guides, and key study takeaways in one organized notebook.
          </p>
        </div>

        {savedItems.length > 0 && (
          <button
            type="button"
            className="btn btn--quiet btn--sm"
            onClick={() =>
              onRequestConfirm({
                title: 'Clear saved workspace?',
                message: 'This will remove all saved assistant replies and bookmarked guides from your workspace.',
                confirmLabel: 'Clear saved items',
                destructive: true,
                onConfirm: onClearSavedItems,
              })
            }
          >
            <Icon name="trash" size={14} />
            Clear all
          </button>
        )}
      </header>

      <div className="roadmap-toolbar">
        <div className="segmented" role="tablist" aria-label="Filter saved items">
          {([
            ['all', 'All Saved'],
            ['mentor_reply', 'AI Insights'],
            ['conversation','Conversations'],
            ['resource', 'Bookmarked Guides'],
            ['roadmap_task', 'Milestones'],
          ] as const).map(([key, label]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={filterType === key}
              className={`segmented__btn ${filterType === key ? 'is-active' : ''}`}
              onClick={() => setFilterType(key)}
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
            placeholder="Search saved items..."
            value={search}
            onChange={e => setSearch(e.target.value)}
            aria-label="Search saved workspace"
          />
        </div>
      </div>

      {copyError && <p role="status">Select the note text to copy it manually.</p>}
      {filtered.length === 0 ? (
        <div className="panel empty-panel">
          <h3>{savedItems.length === 0 ? 'Your Saved Workspace is empty' : 'No saved items match your search'}</h3>
          <p>
            Save replies directly inside <strong>AI Career Assistant</strong> or bookmark curated guides in{' '}
            <strong>Resources</strong> to keep high-value plans handy.
          </p>
          <div className="empty-panel__actions">
            <button type="button" className="btn btn--primary btn--sm" onClick={() => onSelectView('mentor')}>
              Open AI Career Assistant
            </button>
            <button type="button" className="btn btn--secondary btn--sm" onClick={() => onSelectView('resources')}>
              Browse Resources
            </button>
          </div>
        </div>
      ) : (
        <div className="saved-grid">
          {filtered.map((item, idx) => (
            <motion.article
              key={item.id}
              className="saved-card"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.2, delay: Math.min(idx * 0.03, 0.16), ease: EDITORIAL_EASE }}
            >
              <div className="saved-card__head">
                <span className="saved-card__type">
                  {item.type === 'mentor_reply'
                    ? 'AI Insight'
                    : item.type === 'resource'
                      ? 'Curated Guide'
                      : item.type === 'conversation' ? 'Conversation' : 'Milestone'}
                </span>
                <span className="saved-card__date">{item.savedAt && new Date(item.savedAt).toLocaleDateString()}</span>
              </div>
              <h3 className="saved-card__title">{item.title}</h3>
              <div className="saved-card__body">
                {item.type === 'mentor_reply' || item.type === 'conversation' ? (
                  <>
                    <MarkdownRenderer sourceLinksOnly content={item.content} webSources={item.webSources} />
                    {!!item.sources?.length && <details><summary>Retrieved guides</summary>
                      {item.sources.map(source => <p key={source.source_id}>{source.title} · {source.section}<br />{source.excerpt}</p>)}
                    </details>}
                  </>
                ) : (
                  <p>{item.content}</p>
                )}
              </div>
              <div className="saved-card__actions">
                {item.type === "resource" && item.sourcePath && <button className="btn btn--secondary btn--sm" onClick={()=>onOpenGuide(item.sourcePath!)}>Read guide</button>}
                <button type="button" className="btn btn--quiet btn--sm" onClick={() => copy(item.title + '\n\n' + item.content, item.id)}>
                  <Icon name={copiedId === item.id ? 'check' : 'copy'} size={13} />
                  {copiedId === item.id ? 'Copied' : 'Copy'}
                </button>
                <button
                  type="button"
                  className="btn btn--quiet btn--sm"
                  onClick={() => onAskAssistant(`Build on this saved note and help me take the next step: ${item.title}`, 'career')}
                >
                  Follow up
                </button>
                <button
                  type="button"
                  className="btn btn--quiet btn--sm"
                  onClick={() => onDeleteSavedItem(item.id)}
                >
                  <Icon name="trash" size={13} />
                  Remove
                </button>
              </div>
            </motion.article>
          ))}
        </div>
      )}
    </EditorialStage>
  );
};
