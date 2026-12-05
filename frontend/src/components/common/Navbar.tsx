import React from 'react';
import { ServiceStatusState, WorkspaceView } from '../../types';
import { ResolvedThemeMode, ThemePreference } from '../../hooks/useTheme';
import { Icon } from './Icon';
import { WORKSPACE_NAV_ITEMS } from './Sidebar';

interface NavbarProps {
  activeView: WorkspaceView;
  onSelectView: (view: WorkspaceView) => void;
  onOpenMobileSidebar: () => void;
  onOpenCommandPalette: () => void;
  theme: ResolvedThemeMode;
  preference: ThemePreference;
  onToggleTheme: () => void;
  statusState: ServiceStatusState;
  statusText: string;
}

export const Navbar: React.FC<NavbarProps> = ({
  activeView,
  onSelectView,
  onOpenMobileSidebar,
  onOpenCommandPalette,
  theme,
  preference,
  onToggleTheme,
  statusState,
  statusText,
}) => {
  const activeMeta = WORKSPACE_NAV_ITEMS.find(i => i.view === activeView) ?? WORKSPACE_NAV_ITEMS[0];

  return (
    <header className="topbar">
      <div className="topbar__inner">
        <div className="topbar__left">
          <button
            type="button"
            className="icon-btn topbar__menu-btn"
            aria-label="Open navigation menu"
            onClick={onOpenMobileSidebar}
          >
            <Icon name="menu" size={18} />
          </button>
          <div className="topbar__crumb">
            <span className="topbar__crumb-root">Workspace</span>
            <span className="topbar__crumb-sep" aria-hidden="true">
              /
            </span>
            <h1 className="topbar__title">{activeMeta.label}</h1>
          </div>
        </div>

        <div className="topbar__tools">
          <button
            type="button"
            className="topbar__cmd-btn"
            aria-label="Open workspace command menu"
            title="Jump to view or launch action"
            onClick={onOpenCommandPalette}
          >
            <Icon name="search" size={14} />
            <span className="topbar__cmd-label">Search workspace</span>
            <kbd className="topbar__cmd-kbd">Ctrl /</kbd>
          </button>

          <div id="status" className="status-pill" data-state={statusState} role="status" aria-live="polite">
            <span className="status-dot" aria-hidden="true"></span>
            <span id="statusText" className="status-pill__text">
              {statusText}
            </span>
          </div>

          <button
            type="button"
            id="themeToggle"
            className="icon-btn theme-toggle"
            aria-pressed={theme === 'dark'}
            aria-label="Toggle Light and Dark Theme"
            title={`Theme: ${preference} (resolved: ${theme})`}
            onClick={onToggleTheme}
          >
            <Icon name={theme === 'dark' ? 'moon' : 'sun'} size={16} />
            <span id="themeToggleLabel" className="theme-toggle__label">
              {theme === 'dark' ? 'Dark' : 'Light'}
            </span>
          </button>

          <details className="account-menu" onBlur={e => { if (!e.currentTarget.contains(e.relatedTarget)) e.currentTarget.open = false; }}
            onKeyDown={e => { if (e.key === 'Escape') { e.currentTarget.open = false; e.currentTarget.querySelector('summary')?.focus(); } }}>
            <summary className="account-shortcut" aria-label="Open account menu"><Icon name="user" size={17}/></summary>
            <div className="account-menu__items">{(['settings','saved'] as const).map(view => <button key={view} onClick={e => {
              e.currentTarget.closest('details')?.removeAttribute('open'); onSelectView(view);
            }}>{view === 'settings' ? 'Profile and settings' : 'Saved workspace'}</button>)}</div>
          </details>
        </div>
      </div>
    </header>
  );
};
