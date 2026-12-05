import React, { useRef, useEffect } from 'react';
import { WebSearchMode } from '../../types';
import { MAX_CHAT_LEN } from '../../utils/validation';
import { Icon } from '../common/Icon';

interface ChatComposerProps {
  inputText: string;
  onChangeText: (text: string) => void;
  busy: boolean;
  focusShortcutNonce?: number;
  webSearchMode?: WebSearchMode;
  onChangeWebSearchMode?: (mode: WebSearchMode) => void;
  onSubmit: (text: string) => void;
  onStop: () => void;
}

const WEB_MODE_OPTIONS: { key: WebSearchMode; label: string; title: string }[] = [
  { key: 'auto', label: 'Auto', title: 'Automatically search the web only when live or recent info is needed' },
  { key: 'on', label: 'Search the web', title: 'Always search the live web for this message' },
  { key: 'off', label: 'Off', title: 'Answer without searching the live web' },
];

export const ChatComposer: React.FC<ChatComposerProps> = ({
  inputText,
  onChangeText,
  busy,
  focusShortcutNonce = 0,
  webSearchMode = 'auto',
  onChangeWebSearchMode,
  onSubmit,
  onStop,
}) => {
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  const resizeTextarea = (el: HTMLTextAreaElement | null) => {
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(168, Math.max(54, el.scrollHeight))}px`;
  };

  useEffect(() => {
    if (!inputText && textareaRef.current) {
      textareaRef.current.style.height = '54px';
    }
  }, [inputText]);

  useEffect(() => {
    if (focusShortcutNonce > 0) {
      textareaRef.current?.focus();
    }
  }, [focusShortcutNonce]);

  const currentLength = inputText.length;
  const nearLimit = currentLength >= Math.floor(MAX_CHAT_LEN * 0.9);

  return (
    <div className="composer">
      <form
        id="chatForm"
        className="chat-form"
        noValidate
        onSubmit={e => {
          e.preventDefault();
          const val = textareaRef.current ? textareaRef.current.value : inputText;
          onSubmit(val);
        }}
      >
        <div className="chat-input-box">
          <label htmlFor="chatInput" className="sr-only">
            Ask a study, career, exam, or wellbeing question
          </label>
          <textarea
            id="chatInput"
            ref={textareaRef}
            className="chat-input"
            rows={2}
            maxLength={MAX_CHAT_LEN}
            disabled={busy}
            value={inputText}
            placeholder="Ask about careers, skills, latest tech updates, projects or exams..."
            onChange={e => {
              onChangeText(e.target.value);
              resizeTextarea(e.target);
            }}
            onKeyDown={e => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                const val = textareaRef.current ? textareaRef.current.value : inputText;
                onSubmit(val);
              }
            }}
          />
          <div className="composer__bar">
            {onChangeWebSearchMode && (
              <div className="composer__web-toggle" role="group" aria-label="Search the web mode">
                <Icon name="globe" size={13} />
                {WEB_MODE_OPTIONS.map(opt => (
                  <button
                    key={opt.key}
                    type="button"
                    data-web-mode={opt.key}
                    aria-pressed={webSearchMode === opt.key}
                    title={opt.title}
                    disabled={busy}
                    className={`composer__web-pill ${webSearchMode === opt.key ? 'is-active' : ''}`}
                    onClick={() => onChangeWebSearchMode(opt.key)}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            )}
            <span className="composer__hint">
              <strong>Enter</strong> send · <strong>Shift+Enter</strong> newline
            </span>
            <span id="chatCharCount" className={`composer__count ${nearLimit ? 'is-near-limit' : ''}`}>
              {`${currentLength} / ${MAX_CHAT_LEN}`}
            </span>
            <button
              type="button"
              id="chatStop"
              className="btn btn--sm btn--secondary"
              hidden={!busy}
              onClick={onStop}
            >
              <Icon name="stop" size={14} />
              Stop
            </button>
            <button type="submit" id="chatSend" className="btn btn--primary btn--sm" disabled={busy}>
              <Icon name="send" size={14} />
              Send
            </button>
          </div>
        </div>
      </form>

      <div id="chatPrivacyNotice" className="privacy-note">
        <span>AI responses can contain mistakes. Verify key academic and career decisions.</span>
        <details>
          <summary>Privacy &amp; safety notice</summary>
          <div className="privacy-note__body">
              <p>Guest chats stay on this site in this browser profile. Other people using the profile may see them.
              Saving can fail if storage fills up. History does not sync.
              Sending a question shares your prompt, recent turns and earlier excerpts with the AI provider.
              Live search may share a query with the search service named in Settings.
              Clearing site data or closing a private window can erase history. Export chats from Conversations to keep a copy.</p>
            <strong>Educational mentorship only (no outcome guarantees):</strong> Career Bhaiya helps you structure
            learning plans, explore roles, and sharpen skills without promising placements or grades. Avoid sharing
            passwords, government IDs, phone numbers, or sensitive financial/medical records in chat. For severe stress
            or emotional crisis, please contact a trusted mentor, campus counselor, or local support helpline. Your
            Placement Predictor inputs stay private. Only the career profile has a sharing option in Settings.
          </div>
        </details>
      </div>
    </div>
  );
};
