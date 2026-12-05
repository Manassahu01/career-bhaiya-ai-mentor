import React, {useEffect, useRef} from 'react';
import { motion } from 'framer-motion';
import { AuthUserSummary, WorkspaceView } from '../../types';
import { BrandMark, Icon, IconName } from './Icon';
import { EDITORIAL_EASE } from './MotionPrimitives';

export interface SidebarNavItem {
  view: WorkspaceView;
  label: string;
  short: string;
  icon: IconName;
  hint: string;
  section: 'Workspace' | 'Career development' | 'Library & tools';
}

export const WORKSPACE_NAV_ITEMS: SidebarNavItem[] = [
  {
    view: 'overview',
    label: 'Overview',
    short: 'Overview',
    icon: 'grid',
    hint: 'Student growth overview & launchpad',
    section: 'Workspace',
  },
  {
    view: 'mentor',
    label: 'AI Career Assistant',
    short: 'Assistant',
    icon: 'message',
    hint: 'Knowledge-grounded career, learning & web research mentor',
    section: 'Workspace',
  },
  {
    view: 'explore',
    label: 'Explore Careers',
    short: 'Explore',
    icon: 'compass',
    hint: 'Compare software, data, AI, product & non-coding roles',
    section: 'Career development',
  },
  {
    view: 'roadmap',
    label: 'Learning Roadmap',
    short: 'Roadmap',
    icon: 'map',
    hint: 'Structured milestones, skills & project tracker',
    section: 'Career development',
  },
  {
    view: 'resources',
    label: 'Resources',
    short: 'Resources',
    icon: 'book',
    hint: 'Curated knowledge base guides & playbooks',
    section: 'Career development',
  },
  {
    view: 'simulator',
    label: 'Placement Predictor',
    short: 'Predictor',
    icon: 'activity',
    hint: 'Optional independent ML placement sensitivity tool',
    section: 'Library & tools',
  },
  {
    view: 'saved',
    label: 'Saved Workspace',
    short: 'Saved',
    icon: 'bookmark',
    hint: 'Saved insights, resources & pinned study notes',
    section: 'Library & tools',
  },
  {
    view: 'settings',
    label: 'Settings',
    short: 'Settings',
    icon: 'settings',
    hint: 'Learning profile, theme & privacy',
    section: 'Library & tools',
  },
];

const SECTIONS: SidebarNavItem['section'][] = ['Workspace', 'Career development', 'Library & tools'];

interface SidebarProps {
  activeView: WorkspaceView;
  collapsed: boolean;
  mobileOpen: boolean;
  onToggleCollapse: () => void;
  onCloseMobile: () => void;
  onSelectView: (view: WorkspaceView) => void;
  savedCount: number;
  profileRole: string;
  authUser?: AuthUserSummary | null;
}

export const Sidebar: React.FC<SidebarProps> = ({
  activeView,
  collapsed,
  mobileOpen,
  onToggleCollapse,
  onCloseMobile,
  onSelectView,
  savedCount,
  profileRole,
  authUser,
}) => {
  const menu = useRef<HTMLElement>(null);
  useEffect(() => {
    if (!mobileOpen || !menu.current) return;
    const previous = document.activeElement;
    const panel = menu.current;
    const items = [...panel.querySelectorAll<HTMLElement>('a,button')].filter(el => el.offsetParent !== null);
    items[0]?.focus();
    const keyboard = (event:KeyboardEvent) => {
      if (event.key === 'Escape') onCloseMobile();
      if (event.key !== 'Tab') return;
      if (event.shiftKey && document.activeElement === items[0]) { event.preventDefault(); items.at(-1)?.focus(); }
      if (!event.shiftKey && document.activeElement === items.at(-1)) { event.preventDefault(); items[0]?.focus(); }
    };
    panel.addEventListener('keydown',keyboard);
    return () => { panel.removeEventListener('keydown',keyboard); if (previous instanceof HTMLElement) previous.focus(); };
  }, [mobileOpen, onCloseMobile]);
  return (
    <>
      {mobileOpen && <div className="sidebar-backdrop" onClick={onCloseMobile} aria-hidden="true" />}

      <aside ref={menu} role={mobileOpen ? "dialog" : undefined} aria-modal={mobileOpen || undefined}
        className={`sidebar ${collapsed ? 'is-collapsed' : ''} ${mobileOpen ? 'is-mobile-open' : ''}`}
        aria-label="Primary workspace navigation"
      >
        <div className="sidebar__head">
          <a
            href="#overview"
            className="brand"
            aria-label="Career Bhaiya home"
            onClick={e => {
              e.preventDefault();
              onSelectView('overview');
              onCloseMobile();
            }}
          >
            <BrandMark size={30} />
            {!collapsed && (
              <div className="brand__stack">
                <span className="brand__name">Career Bhaiya</span>
                <span className="brand__sub">Learn. Build. Become.</span>
              </div>
            )}
          </a>

          <button
            type="button"
            className="icon-btn sidebar__collapse-btn"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            onClick={onToggleCollapse}
          >
            <Icon name={collapsed ? 'chevronRight' : 'sidebar'} size={16} />
          </button>

          <button
            type="button"
            className="icon-btn sidebar__close-btn"
            aria-label="Close navigation menu"
            onClick={onCloseMobile}
          >
            <Icon name="x" size={16} />
          </button>
        </div>

        <nav className="sidebar__nav" aria-label="Workspace views">
          {SECTIONS.map(sectionName => {
            const groupItems = WORKSPACE_NAV_ITEMS.filter(item => item.section === sectionName);
            return (
              <div key={sectionName} className="sidebar__section">
                {!collapsed && <span className="sidebar__section-label">{sectionName}</span>}
                {groupItems.map(item => {
                  const isActive = activeView === item.view;
                  return (
                    <button
                      key={item.view}
                      type="button"
                      className={`sidebar__item ${isActive ? 'is-active' : ''}`}
                      aria-current={isActive ? 'page' : undefined}
                      aria-label={item.label}
                      title={collapsed ? item.label : item.hint}
                      data-tooltip={collapsed ? item.label : undefined}
                      data-view-tab={item.view}
                      onClick={() => {
                        onSelectView(item.view);
                        onCloseMobile();
                      }}
                    >
                      {isActive && (
                        <motion.span
                          layoutId="sidebarActivePill"
                          className="sidebar__active-pill"
                          transition={{ duration: 0.2, ease: EDITORIAL_EASE }}
                          aria-hidden="true"
                        />
                      )}
                      <span className="sidebar__icon-wrap">
                        <Icon name={item.icon} size={17} />
                      </span>
                      {!collapsed && <span className="sidebar__label">{item.label}</span>}
                      {!collapsed && item.view === 'saved' && savedCount > 0 && (
                        <span className="sidebar__badge">{savedCount}</span>
                      )}
                    </button>
                  );
                })}
              </div>
            );
          })}
        </nav>

        <div className="sidebar__foot">
          <button
            type="button"
            className="sidebar__profile-btn"
            onClick={() => {
              onSelectView('settings');
              onCloseMobile();
            }}
            title="Manage workspace profile and privacy"
          >
            <span className="sidebar__avatar" aria-hidden="true">
              <Icon name="user" size={15} />
            </span>
            {!collapsed && (
              <span className="sidebar__profile-copy">
                <span className="sidebar__profile-title">
                  {authUser?.display_name || profileRole || 'Student workspace'}
                </span>
                <span className="sidebar__profile-sub">
                  {authUser ? 'Account settings' : 'Guest · On this device'}
                </span>
              </span>
            )}
          </button>
        </div>
      </aside>

      <nav className="tabbar" aria-label="Mobile workspace switcher">
        {[
          WORKSPACE_NAV_ITEMS[0],
          WORKSPACE_NAV_ITEMS[1],
          WORKSPACE_NAV_ITEMS[2],
          WORKSPACE_NAV_ITEMS[3],
          WORKSPACE_NAV_ITEMS[6],
        ].map(item => (
          <button
            key={item.view}
            type="button"
            className={`tabbar__btn ${activeView === item.view ? 'is-active' : ''}`}
            aria-current={activeView === item.view ? 'page' : undefined}
            data-mobile-view={item.view}
            onClick={() => onSelectView(item.view)}
          >
            <Icon name={item.icon} size={18} />
            <span>{item.short}</span>
          </button>
        ))}
      </nav>
    </>
  );
};
