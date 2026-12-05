import { publicDemo } from '../../services/runtime';
import { useClipboard } from '../common/useClipboard';
import React, { useRef, useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { ChatMessageItem } from '../../types';
import { LiveSearchIndicator, StreamingMetaState } from '../../hooks/useMentorChat';
import { safeMarkdownUrl } from '../../utils/markdown';
import { Icon } from '../common/Icon';
import { LoadingState } from '../common/LoadingState';
import { EDITORIAL_EASE } from '../common/MotionPrimitives';
import { MarkdownRenderer } from '../common/MarkdownRenderer';

interface ChatMessageListProps {
  messages: ChatMessageItem[];
  busy: boolean;
  streamingContent?: string;
  streamingMeta?: StreamingMetaState | null;
  liveSearch?: LiveSearchIndicator;
  canRegenerate?: boolean;
  onRegenerate?: () => void;
  onSaveReply?: (message: ChatMessageItem) => void;
  onRetryInterrupted?: () => void;
  onQuickPrompt?: (prompt: string) => void;
  onOpenSources?: (source:string) => void;
}

const GUEST_STARTERS = [
  { label: 'Choose a career path', prompt: 'Help me compare frontend development and data analysis. Ask about my interests first.' },
  { label: 'Plan a portfolio project', prompt: 'Help me scope a weekend portfolio project. Ask about my skills and time budget.' },
  { label: 'Practise an interview', prompt: 'Run a mock interview for an entry-level role. Ask which role, then give me one question at a time.' },
];

const WELCOME_QUICK_ACTIONS = [
  { label: 'Career Roadmap', prompt: 'Create a study plan for a Data Analyst job.' },
  { label: 'Skills & SQL', prompt: 'Give me SQL interview questions.' },
  { label: 'Portfolio Projects', prompt: 'Suggest projects for a Data Science portfolio.' },
  { label: 'Resume & Internships', prompt: 'How can I improve my resume as a fresher?' },
  { label: 'Interview Pitch', prompt: "How should I structure my 'Tell me about yourself' answer as a college student?" },
] as const;

export const ChatMessageList: React.FC<ChatMessageListProps> = ({
  messages,
  busy,
  streamingContent,
  streamingMeta,
  liveSearch,
  canRegenerate = false,
  onRegenerate,
  onSaveReply,
  onRetryInterrupted,
  onQuickPrompt,
  onOpenSources,
}) => {
  const stickToLatest = useRef(true);
  const {copiedId,copy,copyError} = useClipboard();
  const [savedIds, setSavedIds] = useState<Record<string, boolean>>({});
  const chatLogRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const logEl = chatLogRef.current;
    if (!logEl) return;
    if (!messages.length) {
      logEl.scrollTop = 0;
    } else if (stickToLatest.current || messages.length === 1 && busy) {
      logEl.scrollTop = logEl.scrollHeight;
    }
  }, [messages, busy, streamingContent]);

  return (
    <div
      id="chatLog"
      ref={chatLogRef}
      onScroll={event => {
        const log = event.currentTarget;
        stickToLatest.current = log.scrollHeight - log.scrollTop - log.clientHeight <= 100;
      }}
      className="chat-log"
      role="log"
      aria-live="polite"
      aria-label="Conversation history"
    >
      <div className={"chat-bubble chat-bubble--ai chat-bubble--welcome" + (publicDemo ? " guest-welcome" : "")} hidden={messages.length > 0}>
        <div id="welcomeBubbleBody" className="assistant-intro">
          <h3>{publicDemo ? 'Where do you want to go next?' : 'What’s your next move?'}</h3>
          <p>Bring a question about your skills, a project, or an interview. Ask in English or Hinglish.</p>
        </div>
        {messages.length === 0 && onQuickPrompt && (
          <div className="chat-welcome-chips" aria-label="Quick start actions">
            {(publicDemo ? GUEST_STARTERS : WELCOME_QUICK_ACTIONS).map(chip => (
              <button
                key={chip.label}
                type="button"
                className="chat-welcome-chip"
                disabled={busy}
                onClick={() => onQuickPrompt(chip.prompt)}
              >
                <span>{chip.label}</span>
                <Icon name="arrowRight" size={12} />
              </button>
            ))}
          </div>
        )}
      </div>

      {copyError && <p role="status">Select the response text to copy it manually.</p>}
      {messages.map((m, idx) => {
        const isUser = m.role === 'user';
        const isLatestModel = !isUser && idx === messages.length - 1;
        return (
          <motion.div
            key={m.id}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.2, ease: EDITORIAL_EASE }}
            className={`chat-bubble ${isUser ? 'chat-bubble--user' : 'chat-bubble--ai'} ${
              m.interrupted ? 'chat-bubble--interrupted' : ''
            }`}
          >
            <div className="chat-bubble__header">
              <div className="chat-bubble__role-group">
                <span className="chat-bubble__role">
                  {isUser ? 'You' : m.interrupted ? 'Career Bhaiya · Interrupted' : 'Career Bhaiya'}
                </span>
              </div>
              {!isUser && (
                <div className="chat-bubble__tools">
                  {onSaveReply && !m.interrupted && (
                    <button
                      type="button"
                      className="chat-copy-reply-btn"
                      onClick={() => {
                        onSaveReply(m);
                        setSavedIds(prev => ({ ...prev, [m.id]: true }));
                      }}
                    >
                      <Icon name={savedIds[m.id] ? 'check' : 'bookmark'} size={14} />
                      {savedIds[m.id] ? 'Saved' : 'Save'}
                    </button>
                  )}
                  <button
                    type="button"
                    className="chat-copy-reply-btn"
                    onClick={() => copy(m.content, m.id)}
                  >
                    <Icon name={copiedId === m.id ? 'check' : 'copy'} size={14} />
                    {copiedId === m.id ? 'Copied!' : 'Copy response'}
                  </button>
                  {isLatestModel && canRegenerate && onRegenerate && !busy && !m.interrupted && (
                    <button
                      type="button"
                      className="chat-copy-reply-btn"
                      onClick={onRegenerate}
                    >
                      <Icon name="refresh" size={14} />
                      Regenerate
                    </button>
                  )}
                </div>
              )}
            </div>
            <div className="chat-bubble__content">
              {isUser ? m.content : <MarkdownRenderer sourceLinksOnly={publicDemo} content={m.content} webSources={m.webSources} />}
            </div>

            {m.interrupted && (
              <div className="chat-interrupted-banner" role="status">
                <Icon name="alert" size={14} />
                <span>Response interrupted before completion. Retrying starts a clean answer.</span>
                {isLatestModel && onRetryInterrupted && (
                  <button
                    type="button"
                    className="btn btn--sm btn--secondary chat-interrupted-banner__retry"
                    disabled={busy}
                    onClick={onRetryInterrupted}
                  >
                    <Icon name="refresh" size={13} />
                    Retry from start
                  </button>
                )}
              </div>
            )}

            {!isUser && m.searchDisclosure && (
              <div className="chat-search-disclosure" role="status">
                <Icon name="info" size={13} />
                <span>{m.searchDisclosure}</span>
              </div>
            )}

            {!isUser && ((m.webSources && m.webSources.length > 0) || (m.sources && m.sources.length > 0)) && (
              <div className="chat-sources-panel" aria-label="Grounded sources">
                <div className="chat-sources-panel__summary">
                  <Icon name={m.webSources && m.webSources.length > 0 ? 'globe' : 'book'} size={13} />
                  <span>
                    Found {(m.webSources?.length ?? 0) + (m.sources?.length ?? 0)}{' '}
                    {(m.webSources?.length ?? 0) + (m.sources?.length ?? 0) === 1 ? 'source' : 'sources'}
                  </span>
                </div>

                {m.webSources && m.webSources.length > 0 && (
                  <div className="web-sources-grid" aria-label="Web citations">
                    {m.webSources.map(src => {
                      const safeHref = src.url ? safeMarkdownUrl(src.url) : '';
                      if (!safeHref) return null;
                      return (
                        <a
                          key={src.source_id}
                          href={safeHref}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="web-source-card"
                          title={src.excerpt || src.title}
                        >
                          <span className="web-source-card__idx">[{src.citation_index ?? '•'}]</span>
                          <span className="web-source-card__body">
                            <span className="web-source-card__title">{src.title}</span>
                            <span className="web-source-card__meta">
                              <span>{src.domain || 'Web'}</span>
                              {src.published_date ? <span> · {src.published_date}</span> : null}
                            </span>
                          </span>
                          <Icon name="externalLink" size={12} className="web-source-card__ext" />
                        </a>
                      );
                    })}
                  </div>
                )}

                {m.sources && m.sources.length > 0 && (
                  <div className="chat-sources" aria-label="Curated knowledge sources">
                    <span className="chat-sources__label">Curated guides:</span>
                    <div className="chat-sources__list">
                      {m.sources.map(src => (
                        <button
                          key={src.source_id}
                          type="button"
                          className="chat-source-pill"
                          title={src.section ? `${src.title} — ${src.section}` : src.title}
                          onClick={() => onOpenSources?.(src.source_id)}
                        >
                          <span>{src.title}</span>
                          {src.category ? (
                            <span className="chat-source-pill__cat">{src.category.replace(/_/g, ' ')}</span>
                          ) : null}
                        </button>
                      ))}
                    </div>
                    {m.sources.some(source => source.excerpt) && <details className="chat-passages">
                      <summary>Read the retrieved passages</summary>
                      {m.sources.filter(source => source.excerpt).map(source => <blockquote key={source.source_id}>
                        <strong>{source.title} · {source.section}</strong><p>{source.excerpt}</p>
                      </blockquote>)}
                    </details>}
                  </div>
                )}
              </div>
            )}
          </motion.div>
        );
      })}

      {busy && streamingContent ? (
        <motion.div
          id="chatStreamingBubble"
          className="chat-bubble chat-bubble--ai chat-bubble--streaming"
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.16, ease: EDITORIAL_EASE }}
        >
          <div className="chat-bubble__header">
            <div className="chat-bubble__role-group">
              <div className="chat-bubble__role">Career Bhaiya · Streaming</div>
            </div>
          </div>
          <div className="chat-bubble__content">
            <MarkdownRenderer sourceLinksOnly={publicDemo} content={streamingContent} webSources={streamingMeta?.webSources} />
          </div>
        </motion.div>
      ) : (
        busy && (
          <motion.div
            className="chat-thinking-wrap"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.16, ease: EDITORIAL_EASE }}
          >
            {liveSearch?.phase === 'searching' && (
              <div id="chatSearchingIndicator" className="chat-searching-row" role="status">
                <Icon name="globe" size={14} />
                <span>Searching the web...</span>
              </div>
            )}
            <LoadingState id="chatTypingBubble" label={liveSearch?.phase === 'retrieving' ? 'Reading career guides…' : liveSearch?.phase === 'searching' ? 'Checking sources…' : 'Preparing your reply…'} />
          </motion.div>
        )
      )}
    </div>
  );
};
