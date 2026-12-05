import { StarterPrompt, SupportDomainKey } from '../../types';
import { IconName } from '../common/Icon';

export const STARTER_PROMPTS: StarterPrompt[] = [
  {
    id: 'acad-1',
    category: 'academic',
    badge: 'Academic Help · Programming',
    prompt: 'Explain Python OOP with examples.',
  },
  {
    id: 'acad-2',
    category: 'academic',
    badge: 'Academic Help · Databases',
    prompt: 'Give me SQL interview questions.',
  },
  {
    id: 'acad-3',
    category: 'academic',
    badge: 'Academic Help · Hinglish',
    prompt: 'Explain DBMS normalization and ACID properties in simple Hinglish with examples.',
  },
  {
    id: 'career-1',
    category: 'career',
    badge: 'Career Guidance · Placements',
    prompt: 'How can I prepare for campus placements?',
  },
  {
    id: 'career-2',
    category: 'career',
    badge: 'Career Guidance · Roadmap',
    prompt: 'Create a study plan for a Data Analyst job.',
  },
  {
    id: 'career-3',
    category: 'career',
    badge: 'Career Guidance · Resume',
    prompt: 'How can I improve my resume as a fresher?',
  },
  {
    id: 'exam-1',
    category: 'exam',
    badge: 'Exam & Project Prep · Portfolio',
    prompt: 'Suggest projects for a Data Science portfolio.',
  },
  {
    id: 'exam-2',
    category: 'exam',
    badge: 'Exam Preparation · Revision',
    prompt: 'Create a 7-day semester exam revision timetable for 5 subjects using active recall.',
  },
  {
    id: 'exam-3',
    category: 'exam',
    badge: 'Exam Preparation · Viva',
    prompt: 'How should I prepare for my final-year project viva and defend my architecture?',
  },
  {
    id: 'growth-1',
    category: 'growth',
    badge: 'Personal Growth · Communication',
    prompt: 'How can I improve my English communication and confidence for HR interviews?',
  },
  {
    id: 'growth-2',
    category: 'growth',
    badge: 'Personal Growth · Habits',
    prompt: 'How can I build a productive daily study routine and stop procrastinating?',
  },
  {
    id: 'growth-3',
    category: 'growth',
    badge: 'Personal Growth · Interview Pitch',
    prompt: "How should I structure my 'Tell me about yourself' answer as a college student?",
  },
  {
    id: 'well-1',
    category: 'wellbeing',
    badge: 'Student Wellbeing · Stress',
    prompt: 'I am feeling overwhelmed with exams and placement pressure. How can I manage stress?',
  },
  {
    id: 'well-2',
    category: 'wellbeing',
    badge: 'Student Wellbeing · Resilience',
    prompt: 'How do I stay motivated after facing rejections in campus placements?',
  },
  {
    id: 'well-3',
    category: 'wellbeing',
    badge: 'Student Wellbeing · Balance',
    prompt: 'How can I balance coding practice, college attendance, and 7 hours of sleep without burning out?',
  },
];

export const CATEGORY_TABS: [SupportDomainKey, string, IconName][] = [
  ['academic', 'Academic Help', 'book'],
  ['career', 'Career Guidance', 'briefcase'],
  ['exam', 'Exam Prep', 'pencil'],
  ['growth', 'Personal Growth', 'trend'],
  ['wellbeing', 'Student Wellbeing', 'heart'],
];
