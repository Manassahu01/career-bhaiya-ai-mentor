import { StudentInput } from '../../types';

export const NUM_FIELDS = [
  'study_hours',
  'attendance',
  'sleep_hours',
  'internet_usage',
  'assignments_completed',
  'previous_score',
  'exam_score',
] as const;

export type NumericFieldKey = (typeof NUM_FIELDS)[number];

export const DEFAULTS: StudentInput = {
  branch: 'CSE',
  study_hours: 5.5,
  attendance: 82,
  sleep_hours: 7,
  internet_usage: 3,
  assignments_completed: 14,
  previous_score: 74,
  extracurricular: 'Yes',
  exam_score: 76,
  early: false,
};

export const EXAMPLES: Record<'strong' | 'mid' | 'risk', StudentInput> = {
  strong: {
    branch: 'CSE',
    study_hours: 7.5,
    attendance: 92,
    sleep_hours: 7.5,
    internet_usage: 2.5,
    assignments_completed: 18,
    previous_score: 86,
    extracurricular: 'Yes',
    exam_score: 88,
    early: false,
  },
  mid: {
    branch: 'ECE',
    study_hours: 4.5,
    attendance: 76,
    sleep_hours: 6.5,
    internet_usage: 4.0,
    assignments_completed: 11,
    previous_score: 65,
    extracurricular: 'No',
    exam_score: 62,
    early: false,
  },
  risk: {
    branch: 'MECHANICAL',
    study_hours: 2.0,
    attendance: 58,
    sleep_hours: 5.5,
    internet_usage: 6.5,
    assignments_completed: 5,
    previous_score: 48,
    extracurricular: 'No',
    exam_score: 35,
    early: false,
  },
};

export const BRANCH_OPTIONS = [
  ['b_cse', 'CSE', 'CSE', 'Computer Science'],
  ['b_it', 'IT', 'IT', 'Info Technology'],
  ['b_ece', 'ECE', 'ECE', 'Electronics & Comm'],
  ['b_mech', 'MECHANICAL', 'MECH', 'Mechanical Eng'],
  ['b_civil', 'CIVIL', 'CIVIL', 'Civil Engineering'],
  ['b_eee', 'ELECTRICAL', 'EEE', 'Electrical Eng'],
] as const;

export const NOTICE_TITLES: Record<string, string> = {
  unknown_branch: 'Branch not recognised',
  daily_hours_over_24: 'Daily hours add up to more than 24',
  hours_exceed_day: 'Daily hours add up to more than 24',
  unusual_combination: 'Unusual combination of values',
  extreme_value: 'Value near the edge of the training range',
};

export function toStringMap(input: StudentInput): Record<string, string> {
  return {
    study_hours: String(input.study_hours),
    attendance: String(input.attendance),
    sleep_hours: String(input.sleep_hours),
    internet_usage: String(input.internet_usage),
    assignments_completed: String(input.assignments_completed),
    previous_score: String(input.previous_score),
    exam_score: String(input.exam_score),
  };
}
