import React from 'react';
import { FactorItem, PredictionResponse, ReferenceItem } from '../../types';

interface SensitivityListProps {
  factors: FactorItem[];
  referenceItems: ReferenceItem[];
  prediction: PredictionResponse | null;
  hidden: boolean;
}

export const SensitivityList: React.FC<SensitivityListProps> = ({
  factors,
  referenceItems,
  prediction,
  hidden,
}) => {
  const maxAbsFactor = factors.length > 0 ? Math.max(10, ...factors.map(f => Math.abs(f.impact_points))) : 10;

  return (
    <div id="why" className="why-section" hidden={hidden}>
      <h3>What this estimate is most sensitive to</h3>
      <p className="why-sub">
        Compared with a reference student, changing one input at a time shifts the model&apos;s estimate by the points
        below. These are single-input model sensitivities, <strong>not causes</strong>, and because the logistic curve
        is non-linear they <strong>do not add up exactly</strong> to the total gap (which need not match the sum of
        individual shifts).
      </p>
      <ul id="whyList" className="why-list">
        {factors.map((f, idx) => {
          const sign = f.impact_points >= 0 ? '+' : '';
          const widthPct = Math.min(100, (Math.abs(f.impact_points) / maxAbsFactor) * 100);
          return (
            <li key={idx} className="why-item">
              <div className="why-item__top">
                <span>
                  <strong>{f.label}</strong>
                  {typeof f.display === 'string' ? ` (${f.display})` : ''}
                </span>
                <span className={`why-item__pts ${f.impact_points >= 0 ? 'pos' : 'neg'}`}>
                  {`${sign}${f.impact_points.toFixed(1)} pts`}
                </span>
              </div>
              <div className="diverge" aria-hidden="true">
                <div
                  className={`diverge__fill ${f.impact_points >= 0 ? 'pos' : 'neg'}`}
                  style={{ width: `${widthPct / 2}%` }}
                ></div>
              </div>
            </li>
          );
        })}
      </ul>

      <details id="refDetails" className="disclosure">
        <summary>Show the reference student</summary>
        <div id="refList" className="ref-grid">
          {referenceItems.map((r, idx) => (
            <div key={idx}>
              <b>{`${r.label}: `}</b>
              <span>{typeof r.display === 'string' ? r.display : ''}</span>
            </div>
          ))}
        </div>
      </details>

      <details className="disclosure">
        <summary>Inspect raw API response JSON</summary>
        <pre>
          <code id="resCode">{prediction ? JSON.stringify(prediction, null, 2) : '{}'}</code>
        </pre>
      </details>
    </div>
  );
};
