import React, { useState, useEffect } from 'react';
import {
  ConfirmDialogState,
  ExternalPromptRequest,
  MentorStatusResponse,
  RoadmapRoleKey,
  ServiceStatusState,
  StatusBannerMessage,
  SupportDomainKey,
  WorkspaceView,
} from '../types';
import { useTheme } from '../hooks/useTheme';
import { useWorkspaceStore } from '../hooks/useWorkspaceStore';
import { fetchMentorStatus } from '../services/mentorService';
import { ROADMAP_ROLE_LABELS } from '../utils/storage';
import { WORKSPACE_NAV_ITEMS } from '../components/common/Sidebar';
import { AppLayout } from '../app/AppLayout';
import { OverviewDashboard } from '../components/dashboard/OverviewDashboard';
import { MentorStudio } from '../components/mentor/MentorStudio';
import { ExploreCareersView } from '../components/explore/ExploreCareersView';
import { PlacementSimulator } from '../components/predictor/PlacementSimulator';
import { RoadmapView } from '../components/roadmap/RoadmapView';
const ResourcesView = React.lazy(() => import('../components/resources/ResourcesView').then(module => ({ default:module.ResourcesView })));
import { SavedWorkspaceView } from '../components/saved/SavedWorkspaceView';
import { SettingsView } from '../components/settings/SettingsView';



function currentView(): WorkspaceView {
  return WORKSPACE_NAV_ITEMS.find(item => '#' + item.view === window.location.hash)?.view ?? 'overview';
}

export const WorkspacePage: React.FC = () => {
  const { theme, themeIssue, preference, setThemePreference, toggleTheme } = useTheme();
  const store = useWorkspaceStore();

  const [activeView, setActiveView] = useState<WorkspaceView>(currentView);
  const [requestedGuide, setRequestedGuide] = useState<string | null>(null);
  const [libraryOpened, setLibraryOpened] = useState(currentView() === "resources");
  const [statusState, setStatusState] = useState<ServiceStatusState>('loading');
  const [statusText, setStatusText] = useState('Checking model...');
  const [banner, setBanner] = useState<StatusBannerMessage | null>(null);
  const [mentorStatus, setMentorStatus] = useState<MentorStatusResponse | null>(null);
  const [mentorSettled, setMentorSettled] = useState(false);
  const [externalPromptRequest, setExternalPromptRequest] = useState<ExternalPromptRequest | null>(null);
  const [confirmDialog, setConfirmDialog] = useState<ConfirmDialogState | null>(null);
  const [chatSaveNotice, setChatSaveNotice] = useState('');
  const [conversationCount, setConversationCount] = useState(0);
  const [clearChatsNonce, setClearChatsNonce] = useState(0);

  useEffect(() => {
    document.body.dataset.activeView = activeView;
    if (activeView === "resources") setLibraryOpened(true);
    document.title = (WORKSPACE_NAV_ITEMS.find(item => item.view === activeView)?.label ?? "Workspace") + " · Career Bhaiya";
  }, [activeView]);

  useEffect(() => {
    let active = true;
    fetchMentorStatus()
      .then(res => {
        if (active && res.ok && res.data) {
          setMentorStatus(res.data);
        }
      })
      .finally(() => {
        if (active) setMentorSettled(true);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const navigate = () => { setActiveView(currentView()); window.scrollTo?.({top:0, behavior:'instant'}); };
    window.addEventListener('hashchange', navigate);
    return () => window.removeEventListener('hashchange', navigate);
  }, []);

  const handleSelectView = (view: WorkspaceView) => {
    if (window.location.hash !== "#" + view) window.history.pushState(null, "", "#" + view);
    // Route immediately. EditorialStage owns motion and reduced-motion support.
    setActiveView(view);
    window.scrollTo?.({ top: 0, behavior: 'instant' });
  };

  const openGuide = (source: string) => {
    setRequestedGuide(source);
    handleSelectView('resources');
  };

  const handleLaunchPrompt = (prompt: string, category: SupportDomainKey) => {
    handleSelectView('mentor');
    setExternalPromptRequest({ prompt, category, nonce: Date.now() });
  };

  const handleAdoptRoadmap = (role: RoadmapRoleKey) => {
    store.setSelectedRole(role);
    handleSelectView('roadmap');
  };

  const selectedRoleTitle = ROADMAP_ROLE_LABELS[store.selectedRole];

  return (
    <AppLayout
      activeView={activeView}
      onSelectView={handleSelectView}
      onLaunchPrompt={handleLaunchPrompt}
      theme={theme}
      preference={preference}
      onToggleTheme={toggleTheme}
      statusState={statusState}
      statusText={statusText}
      banner={banner}
      savedCount={store.savedItems.length}
      profileRole={store.profile.targetRole}
      authUser={null}
      toasts={store.toasts}
      onDismissToast={store.dismissToast}
      confirmDialog={confirmDialog}
      onCloseConfirm={() => setConfirmDialog(null)}
      startupProbes={{
        predictorSettled: statusState !== 'loading',
        mentorSettled,
        authSettled: true,
      }}
    >
      {themeIssue && <p role="alert">Theme could not be saved. It applies to this tab only.</p>}
      {store.workspaceWriteNotice && <p role="alert" className="chat-storage-warning">{store.workspaceWriteNotice} Some workspace changes are only in this tab. Export before reloading. <button onClick={store.exportWorkspace}>Export workspace</button></p>}
      {chatSaveNotice && activeView !== 'mentor' && <p role="alert" className="chat-storage-warning">{chatSaveNotice} <a href="#mentor">Open Assistant</a></p>}
      <OverviewDashboard
        visible={activeView === 'overview'}
        profile={store.profile}
        selectedRoleTitle={selectedRoleTitle}
        roleTasks={store.roleTasks}
        completedCount={store.completedCount}
        completionPct={store.completionPct}
        savedCount={store.savedItems.length}
        conversationCount={conversationCount}
        activity={store.activity}
        statusState={statusState}
        statusText={statusText}
        mentorStatus={mentorStatus}
        onSelectView={handleSelectView}
        onToggleTask={store.toggleRoadmapTask}
        onLaunchPrompt={handleLaunchPrompt}
      />

      <MentorStudio
        onStorageNotice={setChatSaveNotice}
        visible={activeView === 'mentor'}
        onOpenGuide={openGuide}
        onPromptConsumed={() => setExternalPromptRequest(null)}
        externalPromptRequest={externalPromptRequest}
        mentorStatus={mentorStatus}
        streamingSupported={Boolean(mentorStatus?.streaming_supported)}
        streamingEnabled={store.streamingEnabled}
        profile={store.profile}
        getProfileContext={store.getOptInMentorProfile}
        nextRoadmapTasks={store.roleTasks.filter(t => !t.completed)}
        onSaveReply={store.saveWorkspaceItem}
        onRecordActivity={(title, detail) => store.recordActivity('mentor', title, detail)}
        onRequestConfirm={setConfirmDialog}
        onSelectView={handleSelectView}
        onSessionCountChange={setConversationCount}
        clearTriggerNonce={clearChatsNonce}
      />

      <ExploreCareersView
        visible={activeView === 'explore'}
        onAskAssistant={handleLaunchPrompt}
        onAdoptRoadmap={handleAdoptRoadmap}
        onSelectView={handleSelectView}
      />

      <PlacementSimulator
        visible={activeView === 'simulator'}
        onStatusChange={(nextState, nextLabel, nextBanner) => {
          setStatusState(nextState);
          setStatusText(nextLabel);
          setBanner(nextBanner);
        }}
      />

      <RoadmapView onOpenGuide={openGuide}
        visible={activeView === 'roadmap'}
        selectedRole={store.selectedRole}
        profile={store.profile}
        onSelectRole={store.setSelectedRole}
        tasks={store.roleTasks}
        completedCount={store.completedCount}
        completionPct={store.completionPct}
        onToggleTask={store.toggleRoadmapTask}
        onAddTask={store.addRoadmapTask}
        onApprovePlanTasks={store.addApprovedPlanTasks}
        onUpdateTaskTitle={store.updateRoadmapTaskTitle}
        onDeleteTask={store.deleteRoadmapTask}
        onSaveTask={store.saveWorkspaceItem}
        onAskMentor={handleLaunchPrompt}
        onRequestConfirm={setConfirmDialog}
        onResetRoadmap={store.clearRoadmap}
      />

      {(libraryOpened || activeView === "resources") && <React.Suspense fallback={<p role="status">Opening library…</p>}><ResourcesView
        visible={activeView === 'resources'}
        requestedGuide={requestedGuide}
        onGuideOpened={() => setRequestedGuide(null)}
        savedItems={store.savedItems}
        onSaveItem={store.saveWorkspaceItem}
        onDeleteSavedItem={store.deleteSavedItem}
        onClearSavedItems={store.clearSavedWorkspace}
        onAskMentor={handleLaunchPrompt}
        onRequestConfirm={setConfirmDialog}
      />

      </React.Suspense>}

      <SavedWorkspaceView onOpenGuide={openGuide}
        visible={activeView === 'saved'}
        savedItems={store.savedItems}
        onDeleteSavedItem={store.deleteSavedItem}
        onClearSavedItems={store.clearSavedWorkspace}
        onAskAssistant={handleLaunchPrompt}
        onSelectView={handleSelectView}
        onRequestConfirm={setConfirmDialog}
      />

      <SettingsView
        visible={activeView === 'settings'}
        themePreference={preference}
        onChangeTheme={setThemePreference}
        profile={store.profile}
        onSaveProfile={store.updateProfile}
        streamingEnabled={store.streamingEnabled}
        onToggleStreaming={store.setStreamingEnabled}
        onClearChats={() => {
          store.clearChatActivity();
          setClearChatsNonce(n => n + 1);

        }}
        onClearRoadmap={store.clearRoadmap}
        onClearSaved={store.clearSavedWorkspace}
        onClearProfile={store.clearProfile}
        onClearAll={async () => {
          store.clearRoadmap();
          store.clearProfile();
          store.clearSavedWorkspace();
          store.clearActivity();
          store.setSelectedRole('data_analyst');
          setClearChatsNonce(n => n + 1);
        }}
        onRequestConfirm={setConfirmDialog}
      />
    </AppLayout>
  );
};
