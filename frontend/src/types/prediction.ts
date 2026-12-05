export type ServiceStatusState = 'loading' | 'online' | 'unavailable' | 'offline';

export interface StatusBannerMessage {
  title: string;
  message: string;
}

export interface StudentInput {
  branch: string;
  study_hours: number;
  attendance: number;
  sleep_hours: number;
  internet_usage: number;
  assignments_completed: number;
  previous_score: number;
  extracurricular: 'Yes' | 'No';
  exam_score: number;
  early: boolean;
}

export interface FactorItem {
  feature: string;
  label: string;
  display: string;
  impact_points: number;
}

export interface ReferenceItem {
  feature: string;
  label: string;
  display: string;
}

export interface InputNoticeItem {
  code: string;
  severity: string;
  message: string;
}

export interface PredictionResponse {
  placement_status: 'Placed' | 'Not Placed';
  placement_probability: number;
  decision_threshold: number;
  model_variant: 'full' | 'early';
  model_name: string;
  top_factors: FactorItem[];
  explanation: {
    method: string;
    reference_student: ReferenceItem[];
    reference_probability: number;
    total_change_points: number;
    sum_of_shown_points: number;
    note: string;
  };
  warnings: InputNoticeItem[];
  data_notice: string;
}

export interface ComparedFamilyMetric {
  model: string;
  cv_roc_auc: number;
  test_accuracy: number;
}

export interface ModelVariantInfo {
  selected_model: string;
  metrics?: {
    accuracy?: number;
    roc_auc?: number;
    [key: string]: unknown;
  };
  metrics_ci95?: {
    accuracy?: [number, number];
    [key: string]: [number, number] | undefined;
  };
  reference_student?: Record<string, number | string>;
  decision_threshold?: number;
  calibration?: string;
  compared?: ComparedFamilyMetric[];
}

export interface ModelInfoResponse {
  trained_at: string;
  n_students: number;
  data_disclosure: string;
  evaluation_profile: string;
  variants: {
    full?: ModelVariantInfo;
    early?: ModelVariantInfo;
  };
}

export interface HealthErrorBody {
  error?: {
    code?: string;
    message?: string;
    action?: string;
  };
}
