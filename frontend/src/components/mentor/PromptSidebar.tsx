import React, { useMemo, useState } from 'react';
import { ConversationSession, SupportDomainKey } from '../../types';
import { Icon } from '../common/Icon';
import { CATEGORY_TABS, STARTER_PROMPTS } from './starterPrompts';

interface PromptSidebarProps {
  collapsed: boolean;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  sessions: ConversationSession[];
  activeSessionId: string;
  onCreateSession: () => void;
  onExport?: () => void;
  onSelectSession: (id: string) => void;
  onRenameSession: (id: string, title: string) => void;
  onDeleteSession: (id: string) => void;
  selectedCategory: SupportDomainKey | 'all';
  onSelectCategory: (cat: SupportDomainKey | 'all') => void;
  busy: boolean;
  onSelectPrompt: (prompt: string) => void;
}

export const PromptSidebar: React.FC<PromptSidebarProps> = ({
  collapsed,
  mobileOpen,
  onCloseMobile,
  sessions,
  activeSessionId,
  onCreateSession,
  onExport,
  onSelectSession,
  onRenameSession,
  onDeleteSession,
  selectedCategory,
  onSelectCategory,
  busy,
  onSelectPrompt,
}) => {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draftTitle, setDraftTitle] = useState('');
  const [searchQuery, setSearchQuery] = useState('');

  const beginRename = (sess: ConversationSession) => {
    setEditingId(sess.id);
    setDraftTitle(sess.title);
  };

  const commitRename = (id: string) => {
    if (draftTitle.trim()) {
      onRenameSession(id, draftTitle.trim());
    }
    setEditingId(null);
  };

  const normalizedQuery = searchQuery.trim().toLowerCase();
  const filteredSessions = useMemo(() => {
    if (!normalizedQuery) return sessions;
    return sessions.filter(sess => {
      if (sess.title.toLowerCase().includes(normalizedQuery)) return true;
      return sess.messages.some(m => m.content.toLowerCase().includes(normalizedQuery));
    });
  }, [normalizedQuery, sessions]);

  return (
    <>
      {mobileOpen && (
        <div className="mentor-rail-backdrop" onClick={onCloseMobile} aria-hidden="true" />
      )}
      <aside
        className={`mentor__rail ${collapsed ? 'is-collapsed' : ''} ${mobileOpen ? 'is-mobile-open' : ''}`}
        aria-label="Conversations and starter prompts"
        hidden={collapsed && !mobileOpen}
      >
        <div className="rail__block rail__block--conversations">
          <div className="rail__head-row">
            <h3 className="rail__title">Conversations</h3>
            <div className="rail__head-actions">
              <button
                type="button"
                className="btn btn--quiet btn--sm"
                disabled={busy}
                onClick={() => {
                  onCreateSession();
                  onCloseMobile();
                }}
                title="Start a new isolated conversation"
              >
                <Icon name="plus" size={14} />
                <span>New</span>
              </button>
              <button
                type="button"
                className="icon-btn mentor-rail__mobile-close"
                aria-label="Close conversation sidebar"
                onClick={onCloseMobile}
              >
                <Icon name="x" size={15} />
              </button>
            </div>
          </div>

          {onExport && <button type="button" className="chat-export" onClick={onExport}>Export chat history</button>}
          <div className="rail__search">
            <Icon name="search" size={14} />
            <input
              id="chatSessionSearch"
              type="search"
              className="rail__search-input"
              value={searchQuery}
              placeholder="Search conversations..."
              aria-label="Search recent conversations"
              onChange={e => setSearchQuery(e.target.value)}
            />
            {searchQuery && (
              <button
                type="button"
                className="rail__search-clear"
                aria-label="Clear conversation search"
                onClick={() => setSearchQuery('')}
              >
                <Icon name="x" size={12} />
              </button>
            )}
          </div>

          {filteredSessions.length === 0 ? (
            <p className="rail__empty">No matching conversations found.</p>
          ) : (
            <ul className="session-list" aria-label="Recent conversations">
              {filteredSessions.map(sess => {
                const isActive = sess.id === activeSessionId;
                const isEditing = editingId === sess.id;
                return (
                  <li key={sess.id} className={`session-item ${isActive ? 'is-active' : ''}`}>
                    {isEditing ? (
                      <form
                        className="session-item__edit"
                        onSubmit={e => {
                          e.preventDefault();
                          commitRename(sess.id);
                        }}
                      >
                        <input
                          type="text"
                          className="session-item__input"
                          value={draftTitle}
                          maxLength={80}
                          autoFocus
                          aria-label="Rename conversation"
                          onChange={e => setDraftTitle(e.target.value)}
                          onBlur={() => commitRename(sess.id)}
                          onKeyDown={e => {
                            if (e.key === 'Escape') {
                              setEditingId(null);
                            }
                          }}
                        />
                      </form>
                    ) : (
                      <>
                        <button
                          type="button"
                          className="session-item__select"
                          disabled={busy}
                          onClick={() => {
                            onSelectSession(sess.id);
                            onCloseMobile();
                          }}
                          title={sess.title}
                        >
                          <span className="session-item__title">{sess.title}</span>
                          <span className="session-item__meta">{sess.messages.length} msgs</span>
                        </button>
                        <div className="session-item__actions">
                          <button
                            type="button"
                            className="session-action-btn"
                            aria-label={`Rename ${sess.title}`}
                            title="Rename conversation"
                            onClick={() => beginRename(sess)}
                          >
                            <Icon name="pencil" size={12} />
                          </button>
                          <button
                            type="button"
                            className="session-action-btn"
                            aria-label={`Delete ${sess.title}`}
                            title="Delete conversation"
                            disabled={busy}
                            onClick={() => onDeleteSession(sess.id)}
                          >
                            <Icon name="trash" size={12} />
                          </button>
                        </div>
                      </>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        <div className="rail__block">
          <h3 className="rail__title">Topics</h3>
          <div className="topic-tabs" role="group" aria-label="Prompt categories">
            <button
              type="button"
              id="chatShowAllPrompts"
              className={selectedCategory === 'all' ? 'topic-tab is-active' : 'topic-tab'}
              aria-pressed={selectedCategory === 'all'}
              onClick={() => onSelectCategory('all')}
            >
              All topics
            </button>
            {CATEGORY_TABS.map(([catKey, label, icon]) => {
              const isActive = selectedCategory === catKey;
              return (
                <button
                  key={catKey}
                  type="button"
                  className={`topic-tab ${isActive ? 'is-active' : ''}`}
                  aria-pressed={isActive}
                  data-cat-tab={catKey}
                  onClick={() => onSelectCategory(catKey)}
                >
                  <Icon name={icon} size={15} />
                  {label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="rail__block rail__block--prompts">
          <h3 className="rail__title">Starter prompts</h3>
          <div className="starter-list" id="chatPrompts">
            {STARTER_PROMPTS.map(item => {
              const isHidden = selectedCategory !== 'all' && item.category !== selectedCategory;
              return (
                <button
                  key={item.id}
                  type="button"
                  className="starter"
                  data-cat={item.category}
                  data-prompt={item.prompt}
                  disabled={busy}
                  hidden={isHidden}
                  onClick={() => {
                    onSelectPrompt(item.prompt);
                    onCloseMobile();
                  }}
                >
                  <span className="starter__topic">{item.badge}</span>
                  <span className="starter__text">{item.prompt}</span>
                </button>
              );
            })}
          </div>
        </div>
      </aside>
    </>
  );
};
