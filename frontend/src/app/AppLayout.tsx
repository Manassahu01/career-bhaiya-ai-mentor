import React, { useEffect, useState, useCallback } from 'react';
import { MotionConfig } from 'framer-motion';
import {
  AuthUserSummary,
  ConfirmDialogState,
  ServiceStatusState,
  StatusBannerMessage,
  SupportDomainKey,
  ToastNotification,
  WorkspaceView,
} from '../types';
import { ResolvedThemeMode, ThemePreference } from '../hooks/useTheme';
import { PointerFollower } from '../components/common/PointerFollower';
import { Sidebar } from '../components/common/Sidebar';
import { Navbar } from '../components/common/Navbar';
import { StatusBanner } from '../components/common/StatusBanner';
import { ToastContainer } from '../components/common/ToastContainer';
import { ConfirmDialog } from '../components/common/ConfirmDialog';
import { CommandPalette } from '../components/common/CommandPalette';
import { ErrorBoundary } from '../components/common/ErrorBoundary';
import { BrandStartupLoader, StartupProbeState } from '../components/common/BrandStartupLoader';

interface AppLayoutProps {
  activeView: WorkspaceView;
  onSelectView: (view: WorkspaceView) => void;
  onLaunchPrompt: (prompt: string, category: SupportDomainKey) => void;
  theme: ResolvedThemeMode;
  preference: ThemePreference;
  onToggleTheme: () => void;
  statusState: ServiceStatusState;
  statusText: string;
  banner: StatusBannerMessage | null;
  savedCount: number;
  profileRole: string;
  authUser?: AuthUserSummary | null;
  toasts: ToastNotification[];
  onDismissToast: (id: string) => void;
  confirmDialog: ConfirmDialogState | null;
  onCloseConfirm: () => void;
  startupProbes: StartupProbeState;
  children: React.ReactNode;
}

export const AppLayout: React.FC<AppLayoutProps> = ({
  activeView,
  onSelectView,
  onLaunchPrompt,
  theme,
  preference,
  onToggleTheme,
  statusState,
  statusText,
  banner,
  savedCount,
  profileRole,
  authUser,
  toasts,
  onDismissToast,
  confirmDialog,
  onCloseConfirm,
  startupProbes,
  children,
}) => {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const closeMobile = useCallback(() => setMobileSidebarOpen(false), []);
  const [commandOpen, setCommandOpen] = useState(false);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === '/') {
        e.preventDefault();
        setCommandOpen(prev => !prev);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  return (
    <MotionConfig reducedMotion="user">
      <div className={`workspace-shell ${sidebarCollapsed ? 'is-sidebar-collapsed' : ''}`}>
        <a href="#main-content" className="skip-link" onClick={event => {
          event.preventDefault();
          document.getElementById('main-content')?.focus();
        }}>
          Skip to main workspace
        </a>

        <Sidebar
          activeView={activeView}
          collapsed={sidebarCollapsed && !mobileSidebarOpen}
          mobileOpen={mobileSidebarOpen}
          onToggleCollapse={() => setSidebarCollapsed(prev => !prev)}
          onCloseMobile={closeMobile}
          onSelectView={onSelectView}
          savedCount={savedCount}
          profileRole={profileRole}
          authUser={authUser}
        />

        <div className="workspace-main">
          <Navbar
            activeView={activeView}
            onSelectView={onSelectView}
            onOpenMobileSidebar={() => setMobileSidebarOpen(true)}
            onOpenCommandPalette={() => setCommandOpen(true)}
            theme={theme}
            preference={preference}
            onToggleTheme={onToggleTheme}
            statusState={statusState}
            statusText={statusText}
          />

          <main id="main-content" className="page" tabIndex={-1}>
            <StatusBanner banner={banner} />

            <ErrorBoundary>{children}</ErrorBoundary>

            <footer id="credit" className="site-footer">
              <p className="site-footer__text">
                <strong>Career Bhaiya</strong> · Learn. Build. Become.
              </p>
              <div className="site-footer__links">
                <a
                  id="ghLink" href="https://github.com/Manassahu01/Student_placement_Prediction_app"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Source Repository
                </a>
                <a
                  href="/docs"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  API documentation
                </a>
              </div>
            </footer>
          </main>
        </div>

        <PointerFollower />
        <BrandStartupLoader probes={startupProbes} />
        <CommandPalette
          open={commandOpen}
          onClose={() => setCommandOpen(false)}
          onSelectView={onSelectView}
          onToggleTheme={onToggleTheme}
          onLaunchPrompt={onLaunchPrompt}
        />
        <ToastContainer toasts={toasts} onDismiss={onDismissToast} />
        <ConfirmDialog dialog={confirmDialog} onCancel={onCloseConfirm} />
      </div>
    </MotionConfig>
  );
};
