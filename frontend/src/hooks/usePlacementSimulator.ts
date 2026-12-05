import { useState, useEffect, useRef, useCallback } from 'react';
import {
  ModelInfoResponse,
  PredictionResponse,
  ServiceStatusState,
  StatusBannerMessage,
  StudentInput,
} from '../types';
import { fetchHealthStatus, fetchModelInfo } from '../services/healthService';
import { buildPredictionPayload, predictPlacement } from '../services/predictionService';
import { extractPredictionValidationFields, isValidPredictionResponse } from '../utils/validation';
import { DEFAULTS, toStringMap } from '../components/predictor/presets';

export function usePlacementSimulator(
  onStatusChange: (
    state: ServiceStatusState,
    label: string,
    banner: StatusBannerMessage | null
  ) => void
) {
  const [formState, setFormState] = useState<StudentInput>(DEFAULTS);
  const [rawStrings, setRawStrings] = useState<Record<string, string>>(() => toStringMap(DEFAULTS));
  const [modelInfo, setModelInfo] = useState<ModelInfoResponse | null>(null);
  const [prediction, setPrediction] = useState<PredictionResponse | null>(null);
  const [stageError, setStageError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  const requestId = useRef(0);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const formStateRef = useRef<StudentInput>(DEFAULTS);
  const rawStringsRef = useRef<Record<string, string>>(toStringMap(DEFAULTS));
  const statusCallbackRef = useRef(onStatusChange);
  statusCallbackRef.current = onStatusChange;

  const runPrediction = useCallback(
    async (
      current: StudentInput = formStateRef.current,
      strings: Record<string, string> = rawStringsRef.current
    ) => {
      const sequence = ++requestId.current;
      if (debounceRef.current) clearTimeout(debounceRef.current);
      const payload = buildPredictionPayload(current, strings);
      setPending(true);
      try {
        const res = await predictPlacement(payload);

        if (requestId.current !== sequence) return;
        if (res.networkError) {
          statusCallbackRef.current('offline', 'Service offline', {
            title: "Can't reach the prediction service",
            message: 'Check that the FastAPI server is running on this address.',
          });
          return;
        }

        if (res.parseError) {
          setStageError('The service returned an unexpected response that could not be parsed.');
          return;
        }

        if (res.status === 422) {
          const fields = extractPredictionValidationFields(res.data);
          setStageError(`Some inputs were rejected by the service. ${fields || 'Check the highlighted values.'}`);
          return;
        }

        if (res.status === 503) {
          statusCallbackRef.current('unavailable', 'Models unavailable', null);
          setStageError('Prediction models are not available right now. Please try again shortly.');
          return;
        }

        if (!res.ok) {
          setStageError('The service returned an unexpected response.');
          return;
        }

        if (!isValidPredictionResponse(res.data)) {
          setStageError('The service returned an unexpected response format.');
          return;
        }

        statusCallbackRef.current('online', 'Model online', null);
        setStageError(null);
        setPrediction(res.data);
      } finally {
        if (sequence === requestId.current) setPending(false);
      }
    },
    []
  );

  useEffect(() => {
    let active = true;
    const boot = async () => {
      const [hRes, mRes] = await Promise.all([fetchHealthStatus(), fetchModelInfo()]);
      if (!active) return;

      if (hRes.networkError) {
        statusCallbackRef.current('offline', 'Service offline', {
          title: "Can't reach the prediction service",
          message: 'Verify that the FastAPI backend is running.',
        });
        return;
      }

      if (hRes.status === 503) {
        statusCallbackRef.current('unavailable', 'Models unavailable', {
          title:'Prediction models are not available', message:'The placement model is temporarily unavailable.',
        });
        return;
      }

      if (!hRes.ok) {
        statusCallbackRef.current('offline', 'Service offline', {
          title: "Can't reach the prediction service",
          message: 'The health endpoint returned an unexpected status.',
        });
        return;
      }

      if (mRes.ok && mRes.data && active) {
        setModelInfo(mRes.data);
      }
      statusCallbackRef.current('online', 'Model online', null);
      await runPrediction(DEFAULTS, rawStringsRef.current);
    };
    boot();
    return () => {
      active = false;
      requestId.current++;
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, [runPrediction]);

  const applyPreset = useCallback(
    (preset: StudentInput) => {
      const nextStrings = toStringMap(preset);
      formStateRef.current = preset;
      rawStringsRef.current = nextStrings;
      setFormState(preset);
      setRawStrings(nextStrings);
      runPrediction(preset, nextStrings);
    },
    [runPrediction]
  );

  const updateNumericField = useCallback(
    (key: keyof StudentInput, valStr: string, debounceMs: number) => {
      requestId.current++;
      const numVal = parseFloat(valStr);
      const nextStrings = { ...rawStringsRef.current, [key]: valStr };
      const nextState = {
        ...formStateRef.current,
        [key]: Number.isNaN(numVal) ? formStateRef.current[key] : numVal,
      };
      rawStringsRef.current = nextStrings;
      formStateRef.current = nextState;
      setRawStrings(nextStrings);
      setFormState(nextState);
      if (debounceRef.current) clearTimeout(debounceRef.current);
      debounceRef.current = setTimeout(() => {
        runPrediction(nextState, nextStrings);
      }, debounceMs);
    },
    [runPrediction]
  );

  const updateImmediateField = useCallback(
    <K extends keyof StudentInput>(key: K, value: StudentInput[K]) => {
      const next = { ...formStateRef.current, [key]: value };
      formStateRef.current = next;
      setFormState(next);
      runPrediction(next, rawStringsRef.current);
    },
    [runPrediction]
  );

  return {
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
  };
}
