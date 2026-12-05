import React from 'react';
import { ModelVariantInfo, StudentInput } from '../../types';
import { formatModelDescription } from '../../utils/formatters';
import { Icon } from '../common/Icon';
import { DEFAULTS, EXAMPLES } from '../predictor/presets';

interface ModelSummaryBarProps {
  variantInfo?: ModelVariantInfo;
  onApplyPreset: (preset: StudentInput) => void;
}

export const ModelSummaryBar: React.FC<ModelSummaryBarProps> = ({ variantInfo, onApplyPreset }) => {
  return (
    <header className="sim-head">
      <div className="sim-head__copy">
        <h2 id="pred-h" className="sim-head__title">
          Placement Sensitivity Simulator
        </h2>
        <p id="modelDesc" className="sim-head__sub">
          {formatModelDescription(variantInfo)}
        </p>
      </div>
      <div className="presets" role="group" aria-label="Example student profiles">
        <span className="presets__label">Sample profiles</span>
        <button
          type="button"
          className="btn btn--secondary btn--sm"
          data-example="strong"
          onClick={() => onApplyPreset(EXAMPLES.strong)}
        >
          Strong profile
        </button>
        <button
          type="button"
          className="btn btn--secondary btn--sm"
          data-example="mid"
          onClick={() => onApplyPreset(EXAMPLES.mid)}
        >
          Mid-range
        </button>
        <button
          type="button"
          className="btn btn--secondary btn--sm"
          data-example="risk"
          onClick={() => onApplyPreset(EXAMPLES.risk)}
        >
          Needs support
        </button>
        <button
          type="button"
          className="btn btn--quiet btn--sm"
          id="resetBtn"
          onClick={() => onApplyPreset(DEFAULTS)}
        >
          <Icon name="reset" size={14} />
          Reset
        </button>
      </div>
    </header>
  );
};
