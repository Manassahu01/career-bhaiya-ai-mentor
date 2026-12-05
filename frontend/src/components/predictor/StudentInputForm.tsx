import React from 'react';
import { StudentInput } from '../../types';
import { BRANCH_OPTIONS, NumericFieldKey } from './presets';
import { SliderField } from './SliderField';

interface StudentInputFormProps {
  formState: StudentInput;
  rawStrings: Record<string, string>;
  referenceStudent?: Record<string, number | string>;
  onUpdateNumeric: (key: NumericFieldKey, valStr: string, debounceMs: number) => void;
  onUpdateImmediate: <K extends keyof StudentInput>(key: K, value: StudentInput[K]) => void;
  onSubmitForm: () => void;
}

export const StudentInputForm: React.FC<StudentInputFormProps> = ({
  formState,
  rawStrings,
  referenceStudent,
  onUpdateNumeric,
  onUpdateImmediate,
  onSubmitForm,
}) => {
  const getRef = (key: NumericFieldKey): number | undefined => {
    const val = referenceStudent?.[key];
    return typeof val === 'number' ? val : undefined;
  };

  const getValueStr = (key: NumericFieldKey): string => rawStrings[key] ?? String(formState[key]);

  return (
    <form
      id="form"
      className="sim__form"
      noValidate
      onSubmit={e => {
        e.preventDefault();
        onSubmitForm();
      }}
    >
      <section className="group" aria-labelledby="grp-branch">
        <div className="group__intro">
          <h3 id="grp-branch" className="group__title">
            Academic branch
          </h3>
          <p className="group__hint">Six branches the model was trained on.</p>
        </div>
        <div className="group__body">
          <div className="branch-grid" role="radiogroup" aria-label="Academic branch">
            {BRANCH_OPTIONS.map(([id, val, code, sub]) => (
              <div key={id} className="branch-option">
                <input
                  type="radio"
                  name="branch"
                  id={id}
                  value={val}
                  checked={formState.branch === val}
                  onChange={() => onUpdateImmediate('branch', val)}
                />
                <label htmlFor={id}>
                  <b>{code}</b>
                  <small>{sub}</small>
                </label>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="group" aria-labelledby="grp-habits">
        <div className="group__intro">
          <h3 id="grp-habits" className="group__title">
            Study and attendance
          </h3>
          <p className="group__hint">The yellow tick on each slider marks the reference student.</p>
        </div>
        <div className="group__body fields-grid">
          <SliderField
            fieldKey="study_hours"
            label="Study hours / day"
            unitLabel="0 – 14 hrs"
            min={0}
            max={14}
            step={0.5}
            numStep={0.1}
            minText="0h"
            maxText="14h"
            valueStr={getValueStr('study_hours')}
            referenceValue={getRef('study_hours')}
            onSliderChange={v => onUpdateNumeric('study_hours', v, 80)}
            onNumberChange={v => onUpdateNumeric('study_hours', v, 120)}
          />
          <SliderField
            fieldKey="attendance"
            label="Attendance"
            unitLabel="0 – 100%"
            min={0}
            max={100}
            step={1}
            numStep={1}
            minText="0%"
            maxText="100%"
            valueStr={getValueStr('attendance')}
            referenceValue={getRef('attendance')}
            onSliderChange={v => onUpdateNumeric('attendance', v, 80)}
            onNumberChange={v => onUpdateNumeric('attendance', v, 120)}
          />
        </div>
      </section>

      <section className="group" aria-labelledby="grp-routine">
        <div className="group__intro">
          <h3 id="grp-routine" className="group__title">
            Daily routine
          </h3>
          <p className="group__hint">
            Hours per day. Sleep, study and internet time together should fit in 24 hours.
          </p>
        </div>
        <div className="group__body fields-grid">
          <SliderField
            fieldKey="sleep_hours"
            label="Sleep hours / day"
            unitLabel="3 – 12 hrs"
            min={3}
            max={12}
            step={0.5}
            numStep={0.1}
            minText="3h"
            maxText="12h"
            valueStr={getValueStr('sleep_hours')}
            referenceValue={getRef('sleep_hours')}
            onSliderChange={v => onUpdateNumeric('sleep_hours', v, 80)}
            onNumberChange={v => onUpdateNumeric('sleep_hours', v, 120)}
          />
          <SliderField
            fieldKey="internet_usage"
            label="Internet usage / day"
            unitLabel="0 – 14 hrs"
            min={0}
            max={14}
            step={0.5}
            numStep={0.1}
            minText="0h"
            maxText="14h"
            valueStr={getValueStr('internet_usage')}
            referenceValue={getRef('internet_usage')}
            onSliderChange={v => onUpdateNumeric('internet_usage', v, 80)}
            onNumberChange={v => onUpdateNumeric('internet_usage', v, 120)}
          />
        </div>
      </section>

      <section className="group" aria-labelledby="grp-record">
        <div className="group__intro">
          <h3 id="grp-record" className="group__title">
            Track record and activities
          </h3>
          <p className="group__hint">Scores, assignments and co-curriculars.</p>
        </div>
        <div className="group__body">
          <div className="fields-grid">
            <SliderField
              fieldKey="assignments_completed"
              label="Assignments completed"
              unitLabel="0 – 20"
              min={0}
              max={20}
              step={1}
              numStep={1}
              minText="0"
              maxText="20"
              valueStr={getValueStr('assignments_completed')}
              referenceValue={getRef('assignments_completed')}
              onSliderChange={v => onUpdateNumeric('assignments_completed', v, 80)}
              onNumberChange={v => onUpdateNumeric('assignments_completed', v, 120)}
            />
            <SliderField
              fieldKey="previous_score"
              label="Previous academic score"
              unitLabel="0 – 100"
              min={0}
              max={100}
              step={1}
              numStep={1}
              minText="0"
              maxText="100"
              valueStr={getValueStr('previous_score')}
              referenceValue={getRef('previous_score')}
              onSliderChange={v => onUpdateNumeric('previous_score', v, 80)}
              onNumberChange={v => onUpdateNumeric('previous_score', v, 120)}
            />
            <SliderField
              fieldKey="exam_score"
              label="Final exam score"
              unitLabel="0 – 100"
              min={0}
              max={100}
              step={1}
              numStep={1}
              minText="0"
              maxText="100"
              valueStr={getValueStr('exam_score')}
              referenceValue={getRef('exam_score')}
              dimmed={formState.early}
              onSliderChange={v => onUpdateNumeric('exam_score', v, 80)}
              onNumberChange={v => onUpdateNumeric('exam_score', v, 120)}
            />

            <div className="field">
              <div className="field__top">
                <span id="extra-label">Extracurricular activities</span>
                <span className="field__unit">Clubs, sports, volunteering</span>
              </div>
              <div className="seg-row" role="radiogroup" aria-labelledby="extra-label">
                {(['Yes', 'No'] as const).map(opt => (
                  <div key={opt} className="seg-opt">
                    <input
                      type="radio"
                      name="extracurricular"
                      id={`extra_${opt.toLowerCase()}`}
                      value={opt}
                      checked={formState.extracurricular === opt}
                      onChange={() => onUpdateImmediate('extracurricular', opt)}
                    />
                    <label htmlFor={`extra_${opt.toLowerCase()}`}>{opt}</label>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="switch-row">
            <label htmlFor="early" className="switch-row__label">
              Early-warning mode (omit final exam score)
              <small>Uses the 8-feature model; not validated for use before exams</small>
            </label>
            <input
              type="checkbox"
              id="early"
              className="switch"
              role="switch"
              checked={formState.early}
              onChange={e => onUpdateImmediate('early', Boolean(e.target.checked))}
            />
          </div>
        </div>
      </section>

      <div className="form-actions">
        <span className="form-actions__note">
          Gender and student ID are never collected or sent in prediction requests.
        </span>
        <button type="submit" className="btn btn--primary">
          Update estimate
        </button>
      </div>
    </form>
  );
};
