import React, { useState, useEffect } from 'react';
import { CareerProfile, ConfirmDialogState } from '../../types';
import { ThemePreference } from '../../hooks/useTheme';
import { Icon } from '../common/Icon';
import { EditorialStage } from '../common/MotionPrimitives';

interface SettingsViewProps {
  visible: boolean;
  themePreference: ThemePreference;
  onChangeTheme: (pref: ThemePreference) => void;
  profile: CareerProfile;
  onSaveProfile: (profile: CareerProfile) => void;
  streamingEnabled: boolean;
  onToggleStreaming: (enabled: boolean) => void;
  onClearChats: () => void;
  onClearRoadmap: () => void;
  onClearSaved: () => void;
  onClearProfile: () => void;
  onClearAll: () => void;
  onRequestConfirm: (dialog: ConfirmDialogState) => void;
}

export const SettingsView: React.FC<SettingsViewProps> = ({
  visible,
  themePreference,
  onChangeTheme,
  profile,
  onSaveProfile,
  streamingEnabled,
  onToggleStreaming,
  onClearChats,
  onClearRoadmap,
  onClearSaved,
  onClearProfile,
  onClearAll,
  onRequestConfirm,
}) => {
  const [draft, setDraft] = useState<CareerProfile>(profile);
  useEffect(() => {
    setDraft(profile);
  }, [profile]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSaveProfile(draft);
  };

  return (
    <EditorialStage
      id="settings-section"
      className="view view--settings"
      dataView="settings"
      ariaLabelledBy="settingsHeading"
      visible={visible}
    >
      <header className="view-header">
        <div>
          
          <h2 id="settingsHeading" className="view-header__title">
            Workspace settings
          </h2>
          <p className="view-header__sub">
            Manage your appearance, learning profile and saved work.
          </p>
        </div>
      </header>

      <div className="settings-grid">
        <section className="panel" aria-labelledby="appearanceTitle">
          <h3 id="appearanceTitle" className="panel__title">
            Appearance
          </h3>
          <p className="panel__sub">Choose Light, Dark, or follow your operating system setting.</p>
          <div className="theme-options" role="radiogroup" aria-label="Theme preference">
            {([
              ['light', 'Light', 'sun'],
              ['dark', 'Dark', 'moon'],
              ['system', 'System', 'monitor'],
            ] as const).map(([value, label, icon]) => (
              <button
                key={value}
                type="button"
                role="radio"
                aria-checked={themePreference === value}
                data-theme-pref={value}
                className={`theme-option ${themePreference === value ? 'is-active' : ''}`}
                onClick={() => onChangeTheme(value)}
              >
                <Icon name={icon} size={16} />
                <span>{label}</span>
              </button>
            ))}
          </div>
        </section>

        <section className="panel" aria-labelledby="assistantPrefsTitle">
          <h3 id="assistantPrefsTitle" className="panel__title">
            AI Assistant Behavior
          </h3>
          <p className="panel__sub">Choose how replies appear.</p>
          <label className="setting-toggle">
            <input
              type="checkbox"
              checked={streamingEnabled}
              onChange={e => onToggleStreaming(e.target.checked)}
            />
            <div>
              <strong>Stream responses token-by-token</strong>
              <span>Shows the answer as it arrives. Stop at any time or retry an interrupted reply.</span>
            </div>
          </label>
        </section>
      </div>

      {visible && <section className="panel demo-privacy" aria-labelledby="privacyHeading">
        <h3 id="privacyHeading">Your browser workspace</h3>
        <p>This browser profile holds your full chat history. Anyone using it can read your work.
          History does not sync across devices. Storage can fill up or be blocked.
          Clearing site data or closing a private window can erase your work.</p>
        <p>When you ask for guidance, the AI provider receives your prompt, recent turns and short excerpts from earlier messages.
          Live search can send a query to Tavily. Only share details you need for the answer.</p>
        <p>On a shared computer, export chats from the Assistant history panel, move the download somewhere private,
          then clear your workspace below and close other tabs.</p>
        <div className="guest-account" aria-describedby="accounts-soon">
          <button type="button" className="btn btn--secondary" disabled aria-describedby="accounts-soon">Login</button>
          <button type="button" className="btn btn--secondary" disabled aria-describedby="accounts-soon">Register</button>
          <small id="accounts-soon">Coming Soon · All tools are open to guests.</small>
        </div>
      </section>}

      <form className="panel profile-form" onSubmit={handleSubmit} aria-labelledby="careerProfileHeading">
        <div className="panel__head">
          <div>
            <h3 id="careerProfileHeading" className="panel__title">
              Optional Career &amp; Learning Profile
            </h3>
            <p className="panel__sub">
              Stored in this browser, separately from the placement simulator.
            </p>
          </div>
          <button type="submit" id="saveProfileBtn" className="btn btn--primary btn--sm">
            Save profile
          </button>
        </div>

        <div className="profile-form__fields">
          <div className="form-field">
            <label htmlFor="profEducation">Education level / degree</label>
            <input
              id="profEducation"
              type="text"
              className="text-input"
              maxLength={120}
              value={draft.educationLevel}
              placeholder="e.g., BTech CSE 3rd year or BCA final year"
              onChange={e => setDraft(prev => ({ ...prev, educationLevel: e.target.value }))}
            />
          </div>
          <div className="form-field">
            <label htmlFor="profRole">Target role</label>
            <input
              id="profRole"
              type="text"
              className="text-input"
              maxLength={120}
              value={draft.targetRole}
              placeholder="e.g., Data Analyst, Product Associate, Full-Stack SDE"
              onChange={e => setDraft(prev => ({ ...prev, targetRole: e.target.value }))}
            />
          </div>
          <div className="form-field">
            <label htmlFor="profSkills">Current skills</label>
            <input
              id="profSkills"
              type="text"
              className="text-input"
              maxLength={300}
              value={draft.currentSkills}
              placeholder="e.g., Python, SQL basics, Figma"
              onChange={e => setDraft(prev => ({ ...prev, currentSkills: e.target.value }))}
            />
          </div>
          <div className="form-field">
            <label htmlFor="profGoals">Learning &amp; career goals</label>
            <input
              id="profGoals"
              type="text"
              className="text-input"
              maxLength={400}
              value={draft.careerGoals}
              placeholder="e.g., Build two portfolio case studies and prepare internship interviews"
              onChange={e => setDraft(prev => ({ ...prev, careerGoals: e.target.value }))}
            />
          </div>
          <div className="form-field">
            <label htmlFor="profLearningStyle">Preferred learning style</label>
            <input
              id="profLearningStyle"
              type="text"
              className="text-input"
              maxLength={100}
              value={draft.preferredLearningStyle}
              placeholder="e.g., Hands-on projects, visual analogies, step-by-step practice"
              onChange={e => setDraft(prev => ({ ...prev, preferredLearningStyle: e.target.value }))}
            />
          </div>
        </div>

        <label className="setting-toggle">
          <input
            id="profConsent"
            type="checkbox"
            checked={draft.shareWithMentor}
            onChange={e => setDraft(prev => ({ ...prev, shareWithMentor: e.target.checked }))}
          />
          <div>
            <strong>Include this Career Profile in AI Career Assistant requests</strong>
            <span>
              Off by default. Even when enabled, placement predictor inputs, scores, and explanations are never sent.
            </span>
          </div>
        </label>
      </form>

      <section className="panel" aria-labelledby="privacyDataHeading">
        <h3 id="privacyDataHeading" className="panel__title">
          Privacy &amp; Data Controls
        </h3>
        <p className="panel__sub">
          Clear individual local workspace categories or reset your workspace data at any time.
        </p>
        <div className="danger-actions">
          <button
            type="button"
            className="btn btn--secondary btn--sm"
            onClick={() =>
              onRequestConfirm({
                title: 'Clear all conversations?',
                message: 'Removes every chat from this browser profile. Saved copies remain in Saved Workspace.',
                confirmLabel: 'Clear chats',
                destructive: true,
                onConfirm: onClearChats,
              })
            }
          >
            Clear chat history
          </button>
          <button
            type="button"
            className="btn btn--secondary btn--sm"
            onClick={() =>
              onRequestConfirm({
                title: 'Reset roadmap progress?',
                message: 'Clears completed checkmarks and custom tasks.',
                confirmLabel: 'Reset roadmap',
                destructive: true,
                onConfirm: onClearRoadmap,
              })
            }
          >
            Reset roadmap
          </button>
          <button
            type="button"
            className="btn btn--secondary btn--sm"
            onClick={() =>
              onRequestConfirm({
                title: 'Clear saved workspace?',
                message: 'Removes all saved insights, guides, and milestones.',
                confirmLabel: 'Clear saved items',
                destructive: true,
                onConfirm: onClearSaved,
              })
            }
          >
            Clear saved items
          </button>
          <button
            type="button"
            className="btn btn--secondary btn--sm"
            onClick={() =>
              onRequestConfirm({
                title: 'Clear career profile?',
                message: 'Clears education, target role, skills, goals, and opt-in consent.',
                confirmLabel: 'Clear profile',
                destructive: true,
                onConfirm: onClearProfile,
              })
            }
          >
            Clear profile
          </button>
          <button
            type="button"
            className="btn btn--danger btn--sm"
            onClick={() =>
              onRequestConfirm({
                title: 'Delete all workspace data?',
                message: 'Removes chat history, roadmap progress, saved items, activity log, and career profile.',
                confirmLabel: 'Delete all data',
                destructive: true,
                onConfirm: onClearAll,
              })
            }
          >
            Delete all workspace data
          </button>
        </div>
      </section>
    </EditorialStage>
  );
};
