import React from 'react';
import { ServiceStatusState, StatusBannerMessage } from '../../types';
import { usePlacementSimulator } from '../../hooks/usePlacementSimulator';
import { Icon } from '../common/Icon';
import { EditorialStage } from '../common/MotionPrimitives';
import { ModelSummaryBar } from '../dashboard/ModelSummaryBar';
import { StudentInputForm } from './StudentInputForm';
import { PredictionStage } from './PredictionStage';

export { DEFAULTS, EXAMPLES, NUM_FIELDS } from './presets';
export { REQUEST_ORDER } from '../../services/predictionService';

interface PlacementSimulatorProps {
  visible: boolean;
  onStatusChange: (
    state: ServiceStatusState,
    label: string,
    banner: StatusBannerMessage | null
  ) => void;
}

export const PlacementSimulator: React.FC<PlacementSimulatorProps> = ({ visible, onStatusChange }) => {
  const {
    formState,
    rawStrings,
    modelInfo,
    prediction,
    stageError,
    pending,
    applyPreset,
    updateNumericField,
    updateImmediateField,
    runPrediction,
  } = usePlacementSimulator(onStatusChange);

  const variantKey = formState.early ? 'early' : 'full';
  const variantInfo = modelInfo?.variants?.[variantKey];

  return (
    <EditorialStage
      id="predictor-section"
      className="view view--simulator"
      dataView="simulator"
      ariaLabelledBy="pred-h"
      visible={visible}
    >
      <header className="view-header"><div><h2 className="view-header__title">Placement predictor</h2><p className="view-header__sub">Adjust a student profile to explore how the model responds.</p></div></header>
      <div id="dataNotice" className="notice-strip" role="note" aria-label="Synthetic dataset disclaimer">
        <Icon name="info" size={16} />
        <div className="notice-strip__body">
          <span>Demo uses synthetic data. Results are not real-world placement outcomes.</span>
          <details>
            <summary>Details</summary>
            <div className="notice-strip__more">
              This simulator runs a calibrated Logistic Regression pipeline trained on a synthetic student performance
              dataset of unverified origin. Every probability, interval, and local sensitivity value below describes
              only how the fitted statistical model responds to changes in its nine inputs relative to a synthetic
              reference student—never a real-world causal effect or a guarantee of placement outcomes.
            </div>
          </details>
        </div>
      </div>

      <ModelSummaryBar variantInfo={variantInfo} onApplyPreset={applyPreset} />

      <div className="sim">
        <StudentInputForm
          formState={formState}
          rawStrings={rawStrings}
          referenceStudent={variantInfo?.reference_student}
          onUpdateNumeric={updateNumericField}
          onUpdateImmediate={updateImmediateField}
          onSubmitForm={() => runPrediction()}
        />

        <PredictionStage
          prediction={prediction}
          stageError={stageError}
          pending={pending}
          earlyMode={formState.early}
        />
      </div>
    </EditorialStage>
  );
};
