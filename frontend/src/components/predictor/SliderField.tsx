import React from 'react';
import { clampPct } from '../../utils/formatters';
import { NumericFieldKey } from './presets';

interface SliderFieldProps {
  fieldKey: NumericFieldKey;
  label: string;
  unitLabel: string;
  min: number;
  max: number;
  step: number;
  numStep: number;
  minText: string;
  maxText: string;
  valueStr: string;
  referenceValue?: number;
  dimmed?: boolean;
  onSliderChange: (val: string) => void;
  onNumberChange: (val: string) => void;
}

export const SliderField: React.FC<SliderFieldProps> = ({
  fieldKey,
  label,
  unitLabel,
  min,
  max,
  step,
  numStep,
  minText,
  maxText,
  valueStr,
  referenceValue,
  dimmed = false,
  onSliderChange,
  onNumberChange,
}) => {
  const hasRef = typeof referenceValue === 'number';
  const refVal = hasRef ? referenceValue : 0;
  const refPct = hasRef ? clampPct(((refVal - min) / (max - min)) * 100) : 0;
  const currentVal = parseFloat(valueStr);
  const fillPct = Number.isNaN(currentVal) ? 0 : clampPct(((currentVal - min) / (max - min)) * 100);

  return (
    <div
      id={`field_${fieldKey}`}
      className={`field ${hasRef ? '' : 'no-ref'} ${dimmed ? 'is-dimmed' : ''}`.trim()}
    >
      <div className="field__top">
        <label htmlFor={`n_${fieldKey}`}>{label}</label>
        <span className="field__unit">{dimmed ? 'Not used in early-warning mode' : unitLabel}</span>
      </div>
      <div className="field__controls">
        <div className="range-wrap">
          <input
            type="range"
            className="range"
            id={`r_${fieldKey}`}
            min={min}
            max={max}
            step={step}
            value={valueStr}
            style={{ '--fill': `${fillPct}%` } as React.CSSProperties}
            aria-label={`${label} slider`}
            onChange={e => onSliderChange(e.target.value)}
          />
          <span
            className="avg-tick"
            aria-hidden="true"
            style={hasRef ? { left: `calc(${refPct}% + ${(10 - refPct * 0.2).toFixed(2)}px)` } : undefined}
          ></span>
        </div>
        <input
          type="number"
          className="num-input"
          id={`n_${fieldKey}`}
          min={min}
          max={max}
          step={numStep}
          value={valueStr}
          onChange={e => onNumberChange(e.target.value)}
        />
      </div>
      <div className="field__meta">
        <span>{minText}</span>
        <span className="avg-label">{hasRef ? `ref ${+refVal.toFixed(1)}` : ''}</span>
        <span>{maxText}</span>
      </div>
    </div>
  );
};
