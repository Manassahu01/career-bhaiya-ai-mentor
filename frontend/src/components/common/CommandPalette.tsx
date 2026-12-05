import { useDialogFocus } from '../common/useDialogFocus';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { SupportDomainKey, WorkspaceView } from '../../types';
import { Icon, IconName } from './Icon';
import { WORKSPACE_NAV_ITEMS } from './Sidebar';
import { EDITORIAL_EASE } from './MotionPrimitives';

interface CommandAction {
  id: string;
  group: 'Navigate' | 'Quick Actions';
  label: string;
  hint: string;
  icon: IconName;
  run: () => void;
}

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  onSelectView: (view: WorkspaceView) => void;
  onToggleTheme: () => void;
  onLaunchPrompt: (prompt: string, category: SupportDomainKey) => void;
}

export const CommandPalette: React.FC<CommandPaletteProps> = ({
  open,
  onClose,
  onSelectView,
  onToggleTheme,
  onLaunchPrompt,
}) => {
  const dialogRef = useDialogFocus(open, onClose);
  const [query, setQuery] = useState('');
  const [selectedIndex, setSelectedIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (open) {
      setQuery('');
      setSelectedIndex(0);
      const t = window.setTimeout(() => inputRef.current?.focus(), 20);
      return () => window.clearTimeout(t);
    }
  }, [open]);

  const actions: CommandAction[] = useMemo(
    () => [
      ...WORKSPACE_NAV_ITEMS.map(item => ({
        id: `nav-${item.view}`,
        group: 'Navigate' as const,
        label: item.label,
        hint: item.hint,
        icon: item.icon,
        run: () => onSelectView(item.view),
      })),
      {
        id: 'act-theme',
        group: 'Quick Actions',
        label: 'Switch light / dark theme',
        hint: 'Toggle workspace palette between Warm Ivory and Deep Charcoal',
        icon: 'sun',
        run: onToggleTheme,
      },
      {
        id: 'act-sql',
        group: 'Quick Actions',
        label: 'Ask Assistant: Data Analyst study plan',
        hint: 'Launch tailored roadmap guidance in AI Career Assistant',
        icon: 'message',
        run: () => onLaunchPrompt('Create a study plan for a Data Analyst job.', 'career'),
      },
      {
        id: 'act-resume',
        group: 'Quick Actions',
        label: 'Ask Assistant: Fresher resume review',
        hint: 'Get practical portfolio & resume improvement steps',
        icon: 'fileText',
        run: () => onLaunchPrompt('How can I improve my resume as a fresher?', 'career'),
      },
    ],
    [onSelectView, onToggleTheme, onLaunchPrompt],
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return actions;
    return actions.filter(
      a => a.label.toLowerCase().includes(q) || a.hint.toLowerCase().includes(q) || a.group.toLowerCase().includes(q),
    );
  }, [actions, query]);

  useEffect(() => {
    if (selectedIndex >= filtered.length) {
      setSelectedIndex(0);
    }
  }, [filtered.length, selectedIndex]);

  const execute = (action: CommandAction | undefined) => {
    if (!action) return;
    onClose();
    action.run();
  };

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="cmd-backdrop"
          role="presentation"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.16 }}
          onClick={onClose}
        >
          <motion.div
            ref={dialogRef} className="cmd-dialog"
            role="dialog"
            aria-modal="true"
            aria-label="Quick workspace navigation"
            initial={{ opacity: 0, y: -10, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -8, scale: 0.98 }}
            transition={{ duration: 0.18, ease: EDITORIAL_EASE }}
            onClick={e => e.stopPropagation()}
            onKeyDown={e => {
              if (e.key === 'Escape') {
                e.preventDefault();
                onClose();
              } else if (e.key === 'ArrowDown') {
                e.preventDefault();
                setSelectedIndex(i => (filtered.length ? (i + 1) % filtered.length : 0));
              } else if (e.key === 'ArrowUp') {
                e.preventDefault();
                setSelectedIndex(i => (filtered.length ? (i - 1 + filtered.length) % filtered.length : 0));
              } else if (e.key === 'Enter' && e.target === inputRef.current) {
                e.preventDefault();
                execute(filtered[selectedIndex]);
              }
            }}
          >
            <div className="cmd-dialog__search">
              <Icon name="search" size={16} />
              <input
                ref={inputRef}
                type="search"
                className="cmd-dialog__input"
                placeholder="Jump to view or trigger quick action..."
                value={query}
                onChange={e => setQuery(e.target.value)}
                aria-label="Search commands and workspace views"
              />
              <button type="button" className="cmd-dialog__esc" onClick={onClose}>
                Esc
              </button>
            </div>

            <div className="cmd-dialog__list" role="listbox" aria-label="Workspace commands">
              {filtered.length === 0 ? (
                <p className="cmd-dialog__empty">No workspace views or actions match "{query}".</p>
              ) : (
                filtered.map((item, idx) => (
                  <button
                    key={item.id}
                    type="button"
                    role="option"
                    aria-selected={idx === selectedIndex}
                    className={`cmd-dialog__item ${idx === selectedIndex ? 'is-selected' : ''}`}
                    onMouseEnter={() => setSelectedIndex(idx)}
                    onClick={() => execute(item)}
                  >
                    <span className="cmd-dialog__icon">
                      <Icon name={item.icon} size={15} />
                    </span>
                    <span className="cmd-dialog__copy">
                      <span className="cmd-dialog__label">{item.label}</span>
                      <span className="cmd-dialog__hint">{item.hint}</span>
                    </span>
                    <span className="cmd-dialog__group">{item.group}</span>
                  </button>
                ))
              )}
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};
