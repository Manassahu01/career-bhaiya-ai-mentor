import React from 'react';
import { motion } from 'framer-motion';
import { PredictionResponse } from '../../types';
import { clampPct } from '../../utils/formatters';
import { EDITORIAL_EASE } from '../common/MotionPrimitives';
import { ErrorAlert } from '../common/ErrorAlert';
import { InputNotices } from './InputNotices';
import { SensitivityList } from './SensitivityList';

interface PredictionStageProps {
  prediction: PredictionResponse | null;
  stageError: string | null;
  pending: boolean;
  earlyMode: boolean;
}

export const PredictionStage: React.FC<PredictionStageProps> = ({
  prediction,
  stageError,
  pending,
  earlyMode,
}) => {
  const validWarnings = Array.isArray(prediction?.warnings)
    ? prediction.warnings.filter(w => w && typeof w === 'object' && typeof w.message === 'string' && w.message.trim())
    : [];

  const validFactors = Array.isArray(prediction?.top_factors)
    ? prediction.top_factors.filter(
        f =>
          f &&
          typeof f === 'object' &&
          typeof f.label === 'string' &&
          typeof f.impact_points === 'number' &&
          !Number.isNaN(f.impact_points)
      )
    : [];

  const refItems =
    prediction?.explanation && Array.isArray(prediction.explanation.reference_student)
      ? prediction.explanation.reference_student.filter(r => r && typeof r === 'object' && typeof r.label === 'string')
      : [];

  const isEarlyResult = (prediction && prediction.model_variant === 'early' && earlyMode) || earlyMode;
  const modelNameDisplay = typeof prediction?.model_name === 'string' ? prediction.model_name : 'Logistic Regression';
  const probabilityPct = prediction ? clampPct(prediction.placement_probability * 100) : 0;
  const thresholdPct = clampPct(
    typeof prediction?.decision_threshold === 'number' ? prediction.decision_threshold * 100 : 50
  );
  const verdictKey = prediction ? (prediction.placement_status === 'Placed' ? 'placed' : 'not-placed') : undefined;

  return (
    <>
      <aside
        id="stage"
        className="stage"
        aria-live="polite"
        aria-busy={pending ? 'true' : 'false'}
        data-verdict={verdictKey}
        data-pending={pending ? 'true' : 'false'}
        data-state={prediction ? 'ready' : stageError ? 'error' : 'idle'}
      >
        <div className="stage__top">
          <div className="stage__figure">
            <div className="stage__label">Estimated placement probability</div>
            <div id="bigNum" className="prob-num">
              {prediction ? `${(prediction.placement_probability * 100).toFixed(1)}%` : '—'}
            </div>
          </div>
          <div className="stage__verdict">
            <span id="verdict" className="verdict-pill">
              {prediction ? prediction.placement_status : 'Waiting for input'}
            </span>
            <span id="modelTag" className="stage__model">
              {prediction
                ? isEarlyResult
                  ? `Early-warning model (${modelNameDisplay}; not validated for use before exams)`
                  : `Full model · ${modelNameDisplay}`
                : earlyMode
                ? 'Early-warning model (no exam score; not validated for use before exams)'
                : 'Full model (9 inputs)'}
            </span>
          </div>
        </div>

        <div className="gauge" aria-hidden="true">
          <div className="gauge__track">
            <motion.div
              id="ciFill"
              className="ci-fill"
              initial={false}
              animate={{ width: `${probabilityPct}%` }}
              transition={{ duration: 0.35, ease: EDITORIAL_EASE }}
            />
            <span className="gauge__threshold" style={{ left: `${thresholdPct}%` }}></span>
          </div>
          <div className="gauge__scale">
            <span>0%</span>
            <span className="gauge__scale-mid" style={{ left: `${thresholdPct}%` }}>
              {`Label threshold ${Math.round(thresholdPct)}%`}
            </span>
            <span>100%</span>
          </div>
        </div>

        <div id="resultNotes" className="stage__notes">
          <span id="thresholdNote">
            {`Label rule: "Placed" when the estimated probability is at least ${
              typeof prediction?.decision_threshold === 'number'
                ? Math.round(prediction.decision_threshold * 100)
                : 50
            }%.`}
          </span>
            <span id="dataNote">
              {pending
                ? 'Updating statistical model estimate...'
                : typeof prediction?.data_notice === 'string'
                  ? `${prediction.data_notice} Results are statistical estimates, not placement guarantees.`
                  : 'Demo model trained on synthetic data. Estimates are not placement guarantees.'}
            </span>
        </div>

        <ErrorAlert id="stageError" variant="stage" message={stageError} />

        <InputNotices warnings={validWarnings} hidden={Boolean(stageError) || validWarnings.length === 0} />

        <SensitivityList
          factors={validFactors}
          referenceItems={refItems}
          prediction={prediction}
          hidden={Boolean(stageError)}
        />
      </aside>

      <div className="sim-peek" aria-hidden="true" data-verdict={verdictKey}>
        <span className="sim-peek__label">Placement probability</span>
        <span className="sim-peek__num">
          {prediction ? `${(prediction.placement_probability * 100).toFixed(1)}%` : '—'}
        </span>
        <span className="sim-peek__verdict">{prediction ? prediction.placement_status : 'Waiting'}</span>
      </div>
    </>
  );
};
