import { exportConversations } from '../../utils/guestConversations';
import React, { useState, useEffect, useRef } from 'react';
import {
  CareerProfile,
  
  CareerProfileContextPayload,
  ChatMessageItem,
  ConfirmDialogState,
  ExternalPromptRequest,
  MentorStatusResponse,
  RoadmapTask,
  SavedWorkspaceItem,
  SupportDomainKey,
  WorkspaceView,
} from '../../types';
import { useMentorChat } from '../../hooks/useMentorChat';
import { BrandMark, Icon } from '../common/Icon';
import { EditorialStage } from '../common/MotionPrimitives';
import { ErrorAlert } from '../common/ErrorAlert';
import { PromptSidebar } from './PromptSidebar';
import { ChatMessageList } from './ChatMessageList';
import { ChatComposer } from './ChatComposer';
import { MentorContextDrawer } from './MentorContextDrawer';

export { STARTER_PROMPTS } from './starterPrompts';

interface MentorStudioProps {
  onStorageNotice?: (message: string) => void;
  visible: boolean;
  onOpenGuide: (source:string)=>void;
  onPromptConsumed: () => void;
  externalPromptRequest: ExternalPromptRequest | null;
  mentorStatus?: MentorStatusResponse | null;
  streamingSupported?: boolean;
  streamingEnabled?: boolean;
  profile: CareerProfile;
  getProfileContext: () => CareerProfileContextPayload | undefined;
  nextRoadmapTasks: RoadmapTask[];
  onSaveReply: (item: Omit<SavedWorkspaceItem, 'id' | 'savedAt'>) => void;
  onRecordActivity: (title: string, detail: string) => void;
  onRequestConfirm: (dialog: ConfirmDialogState) => void;
  onSelectView: (view: WorkspaceView) => void;
  onSessionCountChange?: (count: number) => void;
  clearTriggerNonce?: number;
}

export const MentorStudio: React.FC<MentorStudioProps> = ({
  visible, onStorageNotice,
  externalPromptRequest, onPromptConsumed, onOpenGuide,
  mentorStatus,
  streamingSupported = false,
  streamingEnabled = true,
  profile,
  getProfileContext,
  nextRoadmapTasks,
  onSaveReply,
  onRecordActivity,
  onRequestConfirm,
  onSelectView,
  onSessionCountChange,
  clearTriggerNonce = 0,
}) => {
  const [selectedCategory, setSelectedCategory] = useState<SupportDomainKey | 'all'>('all');
  const [contextOpen, setContextOpen] = useState(false);
  const [railCollapsed, setRailCollapsed] = useState(false);
  const [mobileRailOpen, setMobileRailOpen] = useState(false);
  const [focusShortcutNonce, setFocusShortcutNonce] = useState(0);

  const {
    sessions,
    activeSession,
    storageNotice, savingChats, retryStorage, repairStorage, exportOriginal,
    messages,
    streamingContent,
    streamingMeta,
    liveSearch,
    webSearchMode,
    setWebSearchMode,
    inputText,
    setInputText,
    busy,
    errorState,
    canRetry,
    canRegenerate,
    isLocked,
    sendMessage,
    regenerateLastResponse,
    stopGeneration,
    retryLastMessage,
    createNewSession,
    selectSession,
    renameSession,
    deleteSession,
    resetChatSession,
    clearAllSessions,
  } = useMentorChat({
    streamingSupported,
    streamingEnabled,
    getProfileContext,
    onActivity: onRecordActivity,
  });

  useEffect(() => { onStorageNotice?.(storageNotice); }, [storageNotice, onStorageNotice]);
  const lastClearNonceRef = useRef(clearTriggerNonce);
  useEffect(() => {
    onSessionCountChange?.(sessions.filter(session => session.messages.length > 0).length);
  }, [sessions, onSessionCountChange]);

  useEffect(() => {
    if (clearTriggerNonce > lastClearNonceRef.current) {
      lastClearNonceRef.current = clearTriggerNonce;
      clearAllSessions();
    }
  }, [clearTriggerNonce, clearAllSessions]);

  const lastPromptNonceRef = useRef<number | null>(null);
  useEffect(() => {
    if (
      externalPromptRequest &&
      externalPromptRequest.prompt &&
      externalPromptRequest.nonce !== lastPromptNonceRef.current
    ) {
      lastPromptNonceRef.current = externalPromptRequest.nonce;
      onPromptConsumed();
      setSelectedCategory(externalPromptRequest.category);
      sendMessage(externalPromptRequest.prompt, { isRetry: false });
    }
  }, [externalPromptRequest, sendMessage, onPromptConsumed]);

  useEffect(() => {
    if (!visible) return;
    const handleKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setFocusShortcutNonce(n => n + 1);
      }
    };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [visible]);

  const handleDeleteSession = (id: string) => {
    const target = sessions.find(s => s.id === id);
    if (!target || target.messages.length === 0) {
      deleteSession(id);
      return;
    }
    onRequestConfirm({
      title: 'Delete conversation?',
      message: `Remove "${target.title}" and its ${target.messages.length} messages from your workspace?`,
      confirmLabel: 'Delete chat',
      destructive: true,
      onConfirm: () => deleteSession(id),
    });
  };

  const handleSaveReply = (m: ChatMessageItem) => {
    const snippetTitle = m.content.split('\n')[0].replace(/[#*`]/g, '').trim().slice(0, 60) || 'AI Mentor Guidance';
    onSaveReply({
      type: 'mentor_reply',
      title: snippetTitle,
      content: m.content,
      sources: m.sources, webSources: m.webSources,
      category: m.sources?.[0]?.category || 'general',
      sourcePath: m.sources?.[0]?.title,
    });
  };

  const latestWithSources = [...messages]
    .reverse()
    .find(
      m =>
        m.role === 'model' &&
        ((Array.isArray(m.sources) && m.sources.length > 0) ||
          (Array.isArray(m.webSources) && m.webSources.length > 0))
    );
  const latestSourcesCount = (latestWithSources?.sources?.length ?? 0) + (latestWithSources?.webSources?.length ?? 0);
  const activeSourcesCount =
    (streamingMeta?.sources?.length ?? 0) + (streamingMeta?.webSources?.length ?? 0) || latestSourcesCount;

  return (
    <EditorialStage
      id="career-assistant"
      className="view view--mentor"
      dataView="mentor"
      ariaLabelledBy="chat-h"
      visible={visible}
    >
      <div
        className={`mentor ${railCollapsed ? 'is-rail-collapsed' : ''} ${contextOpen ? 'has-context' : ''}`}
        data-started={messages.length > 0 ? 'true' : 'false'}
      >
        <PromptSidebar
          collapsed={railCollapsed}
          mobileOpen={mobileRailOpen}
          onCloseMobile={() => setMobileRailOpen(false)}
          sessions={sessions}
          activeSessionId={activeSession.id}
          onCreateSession={createNewSession}
          onExport={() => exportConversations(sessions)}
          onSelectSession={selectSession}
          onRenameSession={renameSession}
          onDeleteSession={handleDeleteSession}
          selectedCategory={selectedCategory}
          onSelectCategory={setSelectedCategory}
          busy={busy}
          onSelectPrompt={prompt => sendMessage(prompt, { isRetry: false })}
        />

        <div className="mentor__main">
          {storageNotice && <div className="chat-storage-warning" role="alert">{storageNotice} <button type="button" onClick={() => exportConversations(sessions)}>Export chats</button>
            {exportOriginal ? <>
                <button type="button" onClick={exportOriginal}>Export original</button>
                <button type="button" onClick={() => onRequestConfirm({
                  title: 'Replace damaged chat history?',
                  message: 'Save the readable chats shown in this tab. Invalid or duplicate records will be removed. Export the original first.',
                  confirmLabel: 'Replace history', destructive: true, onConfirm: repairStorage,
                })}>Repair</button>
              </>
              : <button type="button" onClick={retryStorage}>Retry save</button>}
          </div>}
          {!storageNotice && <div className="chat-local-state">
            <span role="status">{savingChats ? 'Saving…' : 'Saved in this browser'}</span>
            {' · '}<a href="#settings">Privacy &amp; history</a>
          </div>}
          <header className="mentor__head">
            <div className="mentor__id">
              <button
                type="button"
                className="icon-btn mentor__rail-toggle--desktop"
                aria-label={railCollapsed ? 'Expand conversation sidebar' : 'Collapse conversation sidebar'}
                aria-expanded={!railCollapsed}
                title={railCollapsed ? 'Show sidebar' : 'Hide sidebar'}
                onClick={() => setRailCollapsed(prev => !prev)}
              >
                <Icon name="sidebar" size={16} />
              </button>
              <button
                type="button"
                className="icon-btn mentor__rail-toggle--mobile"
                aria-label="Open conversations and starter prompts"
                aria-expanded={mobileRailOpen}
                onClick={() => setMobileRailOpen(true)}
              >
                <Icon name="sidebar" size={16} />
              </button>
              <span className="mentor__avatar" aria-hidden="true">
                <BrandMark size={32} />
              </span>
              <div className="mentor__title-wrap">
                <h2 id="chat-h" className="mentor__title">
                  AI Career Assistant
                </h2>
                <p className="mentor__sub">
                  Career planning in English or Hinglish.
                </p>
              </div>
            </div>
            <div className="mentor__actions">
              {(mentorStatus?.knowledge_index_loaded || activeSourcesCount > 0 || mentorStatus?.web_search_available) && (
                <span
                  id="groundingStatusBadge"
                  className="grounding-badge"
                  title="Hybrid grounding from curated knowledge guides and live web search"
                >
                  <Icon name={activeSourcesCount > 0 ? 'globe' : 'spark'} size={12} />
                  <span>
                    {liveSearch.phase === 'searching'
                      ? 'Searching web...'
                      : activeSourcesCount > 0
                        ? `Found ${activeSourcesCount} ${activeSourcesCount === 1 ? 'source' : 'sources'}`
                        : mentorStatus?.web_search_available ? 'Guides & web search' : 'Curated guides'}
                  </span>
                </span>
              )}
              <button
                type="button"
                className={`btn btn--quiet btn--sm ${contextOpen ? 'is-active' : ''}`}
                aria-expanded={contextOpen}
                title="Toggle retrieved sources and career context panel"
                onClick={() => setContextOpen(prev => !prev)}
              >
                <Icon name="layers" size={14} />
                <span className="btn__text">
                  Context{latestSourcesCount > 0 ? ` (${latestSourcesCount})` : ''}
                </span>
              </button>
              {messages.length > 0 && !busy && <button className="btn btn--quiet btn--sm" title="Save conversation" onClick={() => onSaveReply({
                type:'conversation', title:activeSession.title, category:'conversation',
                content:messages.map(message => '**' + (message.role === 'user' ? 'You' : 'Career Bhaiya') + '**\n\n' + message.content).join('\n\n'),
              })}><Icon name="bookmark" size={14}/><span className="btn__text">Save chat</span></button>}
              {canRegenerate && (
                <button
                  type="button"
                  id="chatRegenerate"
                  className="btn btn--quiet btn--sm"
                  title="Regenerate the latest assistant response"
                  onClick={regenerateLastResponse}
                >
                  <Icon name="refresh" size={14} />
                  <span className="btn__text">Regenerate</span>
                </button>
              )}
              <button
                type="button"
                id="chatNew"
                disabled={busy}
                className="btn btn--quiet btn--sm"
                title="Start a fresh conversation"
                onClick={createNewSession}
              >
                <Icon name="plus" size={15} />
                <span className="btn__text">New chat</span>
              </button>
              <button
                type="button"
                id="chatClear"
                className="btn btn--quiet btn--sm"
                title="Clear conversation history"
                disabled={busy || messages.length === 0}
                onClick={() => onRequestConfirm({
                  title: 'Clear this chat?',
                  message: 'Remove all messages from this conversation? Saved copies and other chats remain.',
                  confirmLabel: 'Clear this chat', destructive: true, onConfirm: resetChatSession,
                })}
              >
                <Icon name="trash" size={15} />
                <span className="btn__text">Clear chat</span>
              </button>
            </div>
          </header>

          <ChatMessageList
            messages={messages}
            busy={busy}
            streamingContent={streamingContent}
            streamingMeta={streamingMeta}
            liveSearch={liveSearch}
            canRegenerate={canRegenerate}
            onRegenerate={regenerateLastResponse}
            onSaveReply={handleSaveReply}
            onRetryInterrupted={regenerateLastResponse}
            onQuickPrompt={prompt => sendMessage(prompt, { isRetry: false })}
            onOpenSources={onOpenGuide}
          />

          {errorState && <a className="mentor-resource-recovery" href="#resources">Open curated career guides</a>}
          <ErrorAlert
            id="chatError"
            textId="chatErrorText"
            retryId="chatRetry"
            message={errorState?.message ?? null}
            retryable={canRetry}
            onRetry={retryLastMessage}
          />

          <ChatComposer
            inputText={inputText}
            onChangeText={setInputText}
            busy={busy}
            focusShortcutNonce={focusShortcutNonce}
            webSearchMode={webSearchMode}
            onChangeWebSearchMode={setWebSearchMode}
            onSubmit={val => {
              if (!isLocked()) {
                sendMessage(val, { isRetry: false });
              }
            }}
            onStop={stopGeneration}
          />
        </div>

        <MentorContextDrawer
          open={contextOpen}
          onClose={() => setContextOpen(false)}
          messages={messages}
          mentorStatus={mentorStatus}
          profile={profile}
          nextRoadmapTasks={nextRoadmapTasks}
          onSelectPrompt={prompt => sendMessage(prompt, { isRetry: false })}
          onSelectView={onSelectView}
        />
      </div>
    </EditorialStage>
  );
};
