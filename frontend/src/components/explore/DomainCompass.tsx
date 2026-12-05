import React, { useState } from 'react';
import { SupportDomainKey } from '../../types';
import { Icon } from '../common/Icon';
import { DOMAIN_ICONS, DOMAIN_SPOTLIGHTS } from './domainData';

interface DomainCompassProps {
  onLaunchPrompt: (prompt: string, category: SupportDomainKey) => void;
}

export const DomainCompass: React.FC<DomainCompassProps> = ({ onLaunchPrompt }) => {
  const [activeDomain, setActiveDomain] = useState<SupportDomainKey>('academic');

  return (
    <section className="compass" aria-labelledby="compass-h">
      <div className="section-head">
        <h2 id="compass-h" className="section-head__title">
          Start a conversation
        </h2>
        <p className="section-head__sub">
          Choose an area, then send one of its questions straight to the AI Student Mentor.
        </p>
      </div>

      <div className="compass__grid">
        <div className="compass__list" role="tablist" aria-label="Five student support domains">
          {DOMAIN_SPOTLIGHTS.map(d => {
            const isActive = activeDomain === d.key;
            return (
              <button
                key={d.key}
                type="button"
                className={`compass__item ${isActive ? 'is-active' : ''}`}
                role="tab"
                aria-selected={isActive}
                data-domain-tab={d.key}
                onClick={() => setActiveDomain(d.key)}
              >
                <span className="compass__icon">
                  <Icon name={DOMAIN_ICONS[d.key]} size={18} />
                </span>
                <span className="compass__text">
                  <span className="compass__name">{d.title}</span>
                  <span className="compass__desc">{d.shortDesc}</span>
                </span>
              </button>
            );
          })}
        </div>

        <div className="compass__panes">
          {DOMAIN_SPOTLIGHTS.map(d => (
            <div key={d.key} className="pane" data-domain-pane={d.key} hidden={activeDomain !== d.key}>
              <h3 className="pane__title">{d.headline}</h3>
              <p className="pane__desc">{d.description}</p>
              <ul className="topic-list" aria-label={`${d.title} topics`}>
                {d.topics.map(t => (
                  <li key={t}>{t}</li>
                ))}
              </ul>
              <div className="pane__launch">
                <h4 className="pane__launch-title">Ask the mentor</h4>
                <div className="launch-list">
                  {d.prompts.map(pr => (
                    <button
                      key={pr.prompt}
                      type="button"
                      className="launch-row"
                      data-launch-cat={d.key}
                      data-launch-prompt={pr.prompt}
                      onClick={() => onLaunchPrompt(pr.prompt, d.key)}
                    >
                      <span className="launch-row__text">{pr.label}</span>
                      <Icon name="chevronRight" size={16} className="launch-row__chevron" />
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
};
