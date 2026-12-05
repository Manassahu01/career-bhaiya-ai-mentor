import { checkedSources } from '../utils/storage';
import { useState, useRef, useCallback, useEffect } from 'react';
import {
  CareerProfileContextPayload,
  ChatMessageItem,
  ConversationSession,
  ExecutionMode,
  GroundingMode,
  MentorErrorState,
  MentorSourceReference,
  WebSearchMode,
  WebSearchStatus,
} from '../types';
import {
  sendMentorMessage,
  streamMentorMessage,
  StreamMetaPayload,
  StreamSearchPayload,
} from '../services/mentorService';
import {
  MAX_CHAT_LEN,
  NON_RETRYABLE_CHAT_CODES,
  extractChatValidationMessage,
} from '../utils/validation';
import { newId, openGuestConversations } from '../utils/guestConversations';
import { buildContext } from '../utils/chatContext';

interface UseMentorChatOptions {
  streamingSupported?: boolean;
  streamingEnabled?: boolean;
  getProfileContext?: () => CareerProfileContextPayload | undefined;
  onActivity?: (title: string, detail: string) => void;
}

export interface StreamingMetaState {
  sources?: MentorSourceReference[];
  webSources?: MentorSourceReference[];
  groundingMode?: GroundingMode;
  executionMode?: ExecutionMode;
  searchStatus?: WebSearchStatus;
  searchDisclosure?: string | null;
}

export interface LiveSearchIndicator {
  phase: 'idle' | 'retrieving' | 'searching' | 'completed' | 'empty' | 'unavailable';
  webCount: number;
  ragCount: number;
  disclosure?: string | null;
}

function createEmptySession(index = 1): ConversationSession {
  const now = new Date().toISOString();
  return {
    id: newId(),
    title: index === 1 ? 'New conversation' : `Conversation ${index}`,
    createdAt: now,
    updatedAt: now,
    messages: [],
  };
}

function deriveTitleFromPrompt(prompt: string): string {
  const cleaned = prompt.replace(/\s+/g, ' ').trim();
  if (cleaned.length <= 42) return cleaned;
  return `${cleaned.slice(0, 39).trim()}...`;
}

export function useMentorChat(options: UseMentorChatOptions = {}) {
  const [guestFile] = useState(() => openGuestConversations());
  const [storageNotice, setStorageNotice] = useState(guestFile.damaged);
  const [savingChats, setSavingChats] = useState(false);
  const [retrySave, setRetrySave] = useState(0);
  useEffect(() => {
    const changed = () => {
      const warning = guestFile.conflict();
      if (warning) setStorageNotice(warning);
    };
    window.addEventListener('storage', changed);
    return () => window.removeEventListener('storage', changed);
  }, [guestFile]);
  const [sessions, setSessions] = useState<ConversationSession[]>(() => {
    const saved = guestFile.sessions;
    return saved.length > 0 ? saved : [createEmptySession(1)];
  });
  const [activeSessionId, setActiveSessionId] = useState<string>(() => sessions[0].id);
  const [inputText, setInputText] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!busy && !storageNotice && !savingChats) return;
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = true; };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [busy, storageNotice, savingChats]);
  const [webSearchMode, setWebSearchMode] = useState<WebSearchMode>('auto');
  const [liveSearch, setLiveSearch] = useState<LiveSearchIndicator>({
    phase: 'idle',
    webCount: 0,
    ragCount: 0,
  });
  const [streamingContent, setStreamingContent] = useState<string>('');
  const [streamingMeta, setStreamingMeta] = useState<StreamingMetaState | null>(null);
  const [errorState, setErrorState] = useState<MentorErrorState | null>(null);
  const [lastFailedMessage, setLastFailedMessage] = useState<string | null>(null);

  const abortControllerRef = useRef<AbortController | null>(null);
  const busyLockRef = useRef<boolean>(false);
  const requestSeqRef = useRef<number>(0);
  const optionsRef = useRef(options);
  optionsRef.current = options;

  useEffect(() => {
    let active = true;
    setSavingChats(true);
    void guestFile.save(sessions).then(message => {
      if (!active) return;
      setSavingChats(false);
      setStorageNotice(message || guestFile.conflict());
    });
    return () => { active = false; };
  }, [sessions, retrySave, guestFile]);

  useEffect(() => () => { requestSeqRef.current++; abortControllerRef.current?.abort(); }, []);

  const activeSession = sessions.find(s => s.id === activeSessionId) ?? sessions[0];
  const messages = activeSession?.messages ?? [];

  const updateSessionMessages = useCallback(
    (sessionId: string, updater: (prev: ChatMessageItem[]) => ChatMessageItem[], nextTitle?: string) => {
      setSessions(prev =>
        prev.map(sess => {
          if (sess.id !== sessionId) return sess;
          return {
            ...sess,
            title: nextTitle ?? sess.title,
            updatedAt: new Date().toISOString(),
            messages: updater(sess.messages),
          };
        })
      );
    },
    []
  );

  const sendMessage = useCallback(
    async (
      rawText: string,
      { isRetry = false }: { isRetry?: boolean } = {}
    ) => {
      if (busyLockRef.current) return;
      const trimmed = String(rawText || '').trim();
      if (!trimmed) {
        setErrorState({ message: 'Please enter a question before sending.', retryable: false });
        return;
      }
      if (trimmed.length > MAX_CHAT_LEN) {
        setErrorState({
          message: `Your message is ${trimmed.length} characters long (maximum allowed is ${MAX_CHAT_LEN} characters).`,
          retryable: false,
        });
        return;
      }

      const targetSession = sessions.find(s => s.id === activeSessionId) ?? sessions[0];
      const targetId = targetSession.id;
      // A replay sends the preceding turns, but keeps the original exchange
      // on disk until a replacement actually succeeds.
      const transcript = targetSession.messages;
      let promptIndex = transcript.length;
      if (isRetry) {
        while (--promptIndex >= 0 && transcript[promptIndex].role !== 'user') { /* find the last prompt */ }
        if (promptIndex < 0 || transcript[promptIndex].content !== trimmed) return;
      }
      const priorMessages = isRetry ? transcript.slice(0, promptIndex) : transcript;

      busyLockRef.current = true;
      const activeSeq = ++requestSeqRef.current;
      let partialText = '';
      let streamMetaLocal: StreamingMetaState | null = null;

      setErrorState(null);
      setStreamingContent('');
      setStreamingMeta(null);
      setLiveSearch({phase:'idle',webCount:0,ragCount:0});
      setBusy(true);

      if (!isRetry) {
        const shouldAutoTitle =
          priorMessages.length === 0 &&
          (targetSession.title === 'New conversation' || targetSession.title.startsWith('Conversation '));
        const nextTitle = shouldAutoTitle ? deriveTitleFromPrompt(trimmed) : undefined;
        updateSessionMessages(
          targetId,
          () => [
            ...priorMessages,
            {
              id: newId(),
              role: 'user',
              content: trimmed,
              createdAt: new Date().toISOString(),
            },
          ],
          nextTitle
        );
      }
      setInputText('');

      const historyPayload = buildContext(priorMessages, trimmed);
      const profileCtx = optionsRef.current.getProfileContext?.();
      const useStreaming = Boolean(
        optionsRef.current.streamingSupported && optionsRef.current.streamingEnabled !== false
      );

      const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
      abortControllerRef.current = controller;

      const persistInterruptedPartial = () => {
        if (!partialText.trim()) return;
        updateSessionMessages(targetId, prev => [
          ...prev,
          {
            id: newId(),
            role: 'model',
            content: partialText,
            sources: streamMetaLocal?.sources,
            webSources: streamMetaLocal?.webSources,
            groundingMode: streamMetaLocal?.groundingMode,
            executionMode: streamMetaLocal?.executionMode,
            searchStatus: streamMetaLocal?.searchStatus,
            searchDisclosure: streamMetaLocal?.searchDisclosure,
            interrupted: true,
            createdAt: new Date().toISOString(),
          },
        ]);
      };

      try {
        const sendOpts = {
          signal: controller?.signal,
          profileContext: profileCtx,
          webSearch: webSearchMode,
        };

        const result = useStreaming
          ? await streamMentorMessage(
              trimmed,
              historyPayload,
              {
                onSearch: (searchEvt: StreamSearchPayload) => {
                  if (requestSeqRef.current !== activeSeq) return;
                  if (searchEvt.status === 'retrieving' || searchEvt.status === 'skipped') {
                    setLiveSearch({phase:searchEvt.status === 'retrieving' ? 'retrieving' : 'idle',webCount:0,ragCount:searchEvt.rag_source_count ?? 0});
                  } else if (searchEvt.status === 'searching') {
                    setLiveSearch({
                      phase: 'searching',
                      webCount: 0,
                      ragCount: searchEvt.rag_source_count ?? 0,
                    });
                  } else if (searchEvt.status === 'ok') {
                    setLiveSearch({
                      phase: 'completed',
                      webCount: searchEvt.web_source_count ?? searchEvt.web_sources?.length ?? 0,
                      ragCount: searchEvt.rag_source_count ?? searchEvt.sources?.length ?? 0,
                      disclosure: searchEvt.disclosure ?? null,
                    });
                  } else if (searchEvt.status === 'empty') {
                    setLiveSearch({
                      phase: 'empty',
                      webCount: 0,
                      ragCount: searchEvt.rag_source_count ?? 0,
                      disclosure: searchEvt.disclosure ?? null,
                    });
                  } else {
                    setLiveSearch({
                      phase: 'unavailable',
                      webCount: 0,
                      ragCount: searchEvt.rag_source_count ?? 0,
                      disclosure: searchEvt.disclosure ?? null,
                    });
                  }
                },
                onMeta: (meta: StreamMetaPayload) => {
                  if (requestSeqRef.current !== activeSeq) return;
                  const normalizedMeta: StreamingMetaState = {
                    sources: meta.sources,
                    webSources: meta.web_sources,
                    groundingMode:
                      meta.grounding_mode === 'knowledge_grounded' ? 'knowledge_grounded' : 'general_guidance',
                    executionMode: meta.execution_mode,
                    searchStatus: meta.search_status,
                    searchDisclosure: meta.search_disclosure ?? null,
                  };
                  streamMetaLocal = normalizedMeta;
                  setStreamingMeta(normalizedMeta);
                },
                onToken: chunk => {
                  if (requestSeqRef.current !== activeSeq) return;
                  partialText += chunk;
                  setStreamingContent(prev => prev + chunk);
                },
              },
              sendOpts
            )
          : await sendMentorMessage(trimmed, historyPayload, sendOpts);

        if (requestSeqRef.current !== activeSeq) {
          return;
        }

        if (result.aborted || controller?.signal.aborted) {
          if (partialText.trim()) {
            persistInterruptedPartial();
            setLastFailedMessage(trimmed);
            setErrorState({
              message: 'Generation stopped before completion. You can start a fresh retry below.',
              code: 'stream_interrupted',
              retryable: true,
              interrupted: true,
            });
          } else {
            setLastFailedMessage(trimmed);
            setInputText(trimmed);
          }
          return;
        }

        if (result.networkError) {
          if (partialText.trim()) {
            persistInterruptedPartial();
            setLastFailedMessage(trimmed);
            setErrorState({
              message: 'Connection interrupted during streaming. Press Retry for a fresh answer.',
              code: 'stream_interrupted',
              retryable: true,
              interrupted: true,
            });
          } else {
            setLastFailedMessage(trimmed);
            setInputText(trimmed);
            setErrorState({
              message: 'Could not reach /api/chat. Check your connection and press Retry.',
              retryable: true,
            });
          }
          return;
        }

        if (result.parseError) {
          if (partialText.trim()) persistInterruptedPartial();
          setLastFailedMessage(trimmed);
          setInputText(trimmed);
          setErrorState({
            message: 'The career assistant returned an unreadable response. Please press Retry.',
            retryable: true,
          });
          return;
        }

        if (result.status === 422) {
          setLastFailedMessage(null);
          setErrorState({
            message: extractChatValidationMessage(result.data),
            code: 'invalid_input',
            retryable: false,
          });
          return;
        }

        const body = result.data;
        if (!result.ok || !body || body.success === false || typeof body.reply !== 'string' || !body.reply.trim()) {
          const errCode = body?.error?.code ? String(body.error.code) : '';
          const errInterrupted = Boolean(body?.error?.interrupted || partialText.trim());
          if (errInterrupted && partialText.trim()) {
            persistInterruptedPartial();
          } else {
            setInputText(trimmed);
          }
          setLastFailedMessage(trimmed);
          const knownErrors: Record<string, string> = {
            quota_exhausted: 'The AI allowance is exhausted. Your chat stays here. Use curated guides or try again later.',
            stream_interrupted: 'The answer was interrupted. Retry to start a fresh answer.',
            body_too_large: 'This request is too large. Shorten the message or start a new chat.',
            stream_timeout: 'The assistant took too long to start. Please retry.',
          };
          const errMsg = knownErrors[errCode] ?? (result.status === 429
            ? 'Too many requests. Give the assistant a moment before retrying.'
            : 'The career assistant is temporarily unavailable. Please try again shortly.');
          const retryable =
            !NON_RETRYABLE_CHAT_CODES.has(errCode) &&
            (result.status === 429 ||
              result.status === 502 ||
              result.status === 503 ||
              result.status === 504 ||
              errInterrupted);
          setErrorState({
            message: errMsg,
            code: errCode || undefined,
            retryable,
            interrupted: errInterrupted,
            rateLimited: result.status === 429 || errCode === 'rate_limit_exceeded' || errCode === 'quota_exhausted',
          });
          return;
        }

        setLastFailedMessage(null);
        const reply = body.reply.trim();
        const safeSources = checkedSources(body.sources);
        const safeWebSources = checkedSources(body.web_sources, true);
        const groundingMode: GroundingMode =
          body.grounding_mode === 'knowledge_grounded' && safeSources.length > 0
            ? 'knowledge_grounded'
            : 'general_guidance';

        updateSessionMessages(targetId, prev => [
          ...(isRetry ? prev.slice(0, promptIndex + 1) : prev),
          {
            id: newId(),
            role: 'model',
            content: reply,
            sources: safeSources,
            webSources: safeWebSources,
            groundingMode,
            executionMode: body.execution_mode,
            searchStatus: body.search_status,
            searchDisclosure: typeof body.search_disclosure === "string" ? body.search_disclosure : null,
            createdAt: new Date().toISOString(),
          },
        ]);
        optionsRef.current.onActivity?.('Asked AI Career Assistant', 'Opened a career discussion');
      } finally {
        if (requestSeqRef.current === activeSeq) {
          abortControllerRef.current = null;
          busyLockRef.current = false;
          setStreamingContent('');
          setStreamingMeta(null);
          setLiveSearch({ phase: 'idle', webCount: 0, ragCount: 0 });
          setBusy(false);
        }
      }
    },
    [activeSessionId, sessions, updateSessionMessages, webSearchMode]
  );

  const regenerateLastResponse = useCallback(() => {
    if (busyLockRef.current || messages.length === 0) return;
    const lastUserIdx = [...messages].reverse().findIndex(m => m.role === 'user');
    if (lastUserIdx === -1) return;
    const realUserIdx = messages.length - 1 - lastUserIdx;
    const promptToReplay = messages[realUserIdx].content;
    void sendMessage(promptToReplay, { isRetry: true });
  }, [messages, sendMessage]);

  const stopGeneration = useCallback(() => {
    if (abortControllerRef.current) {
      try {
        abortControllerRef.current.abort();
      } catch {
        // Ignore abort error
      }
    }
  }, []);

  const retryLastMessage = useCallback(() => {
    if (!busyLockRef.current && lastFailedMessage) {
      sendMessage(lastFailedMessage, { isRetry: true });
    }
  }, [lastFailedMessage, sendMessage]);

  const createNewSession = useCallback(() => {
    if (busyLockRef.current) return;
    setLastFailedMessage(null);
    setErrorState(null);
    setInputText('');
    const fresh = createEmptySession(sessions.length + 1);
    setActiveSessionId(fresh.id);
    setSessions(prev => [fresh, ...prev]);
  }, [sessions.length]);

  const selectSession = useCallback((id: string) => {
    if (busyLockRef.current) return;
    setErrorState(null);
    setLastFailedMessage(null);
    setActiveSessionId(id);
  }, []);

  const renameSession = useCallback((id: string, nextTitle: string) => {
    const cleaned = nextTitle.trim();
    if (!cleaned) return;
    setSessions(prev => prev.map(s => (s.id === id ? { ...s, title: cleaned.slice(0, 80) } : s)));
  }, []);

  const deleteSession = useCallback(
    (id: string) => {
      if (busyLockRef.current) return;
      if (activeSessionId === id) {
        setErrorState(null);
        setInputText('');
        setLastFailedMessage(null);
      }
      setSessions(prev => {
        const remaining = prev.filter(s => s.id !== id);
        if (remaining.length === 0) {
          const fresh = createEmptySession(1);
          setActiveSessionId(fresh.id);
          return [fresh];
        }
        if (activeSessionId === id) {
          setActiveSessionId(remaining[0].id);
        }
        return remaining;
      });
    },
    [activeSessionId]
  );

  const resetChatSession = useCallback(() => {
    requestSeqRef.current += 1;
    if (abortControllerRef.current) {
      try {
        abortControllerRef.current.abort();
      } catch {
        // Ignore abort cleanup error
      }
      abortControllerRef.current = null;
    }
    busyLockRef.current = false;
    setStreamingContent('');
    setStreamingMeta(null);
    setLastFailedMessage(null);
    setErrorState(null);
    setInputText('');
    setBusy(false);
    updateSessionMessages(activeSession.id, () => [], 'New conversation');
  }, [activeSession.id, updateSessionMessages]);

  const clearAllSessions = useCallback(() => {
    requestSeqRef.current += 1;
    abortControllerRef.current?.abort();
    busyLockRef.current = false;
    setBusy(false);
    const fresh = createEmptySession(1);
    setSessions([fresh]);
    setActiveSessionId(fresh.id);
    setStreamingContent('');
    setStreamingMeta(null);
    setErrorState(null);
    setLastFailedMessage(null);
    setInputText('');
  }, []);

  const latestAssistantMeta = [...messages]
    .reverse()
    .find(m => m.role === 'model' && !m.interrupted);

  return {
    sessions,
    storageNotice, savingChats, retryStorage: () => setRetrySave(n => n + 1),
    repairStorage: () => { guestFile.allowRepair(); setRetrySave(n => n + 1); },
    exportOriginal: guestFile.damaged ? guestFile.exportOriginal : undefined,
    activeSession,
    messages,
    streamingContent,
    streamingMeta,
    liveSearch,
    webSearchMode,
    setWebSearchMode,
    latestAssistantMeta,
    inputText,
    setInputText,
    busy,
    errorState,
    canRetry: Boolean(errorState?.retryable && lastFailedMessage),
    canRegenerate: !busy && messages.some(m => m.role === 'user') && messages.some(m => m.role === 'model'),
    isLocked: () => busyLockRef.current,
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
  };
}
