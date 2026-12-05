import { DomainSpotlight, SupportDomainKey } from '../../types';
import { IconName } from '../common/Icon';

export const DOMAIN_ICONS: Record<SupportDomainKey, IconName> = {
  academic: 'book',
  career: 'briefcase',
  exam: 'pencil',
  growth: 'trend',
  wellbeing: 'heart',
};

export const DOMAIN_SPOTLIGHTS: DomainSpotlight[] = [
  {
    key: 'academic',
    num: '01',
    title: 'Academic Help',
    shortDesc: 'Programming, core CS, mathematics, statistics, commerce & humanities explained step by step.',
    badge: 'Pillar 01 · Academic Help',
    headline: 'Master complex university subjects with clear analogies and worked examples.',
    description:
      'Whether you are debugging recursion in Python, normalizing DBMS tables, understanding Operating Systems deadlock, or studying Statistics, Economics, or Management, the mentor breaks concepts down from first principles.',
    topics: [
      'Python, Java & C++',
      'SQL & DBMS Normalization',
      'DSA, OS & Computer Networks',
      'Mathematics, Stats & Commerce',
    ],
    prompts: [
      { label: '"Explain Python OOP with examples."', prompt: 'Explain Python OOP with examples.' },
      {
        label: '"Explain DBMS normalization (1NF to BCNF) in simple Hinglish."',
        prompt: 'Explain DBMS normalization and ACID properties in simple Hinglish with examples.',
      },
      {
        label: '"Explain OS process vs thread and deadlock conditions."',
        prompt: 'Explain Operating Systems process vs thread and the 4 Coffman deadlock conditions with examples.',
      },
    ],
  },
  {
    key: 'career',
    num: '02',
    title: 'Career Guidance',
    shortDesc: 'Role roadmaps, fresher resume strategy, portfolio projects & higher-education decisions.',
    badge: 'Pillar 02 · Career Guidance',
    headline: 'Build practical career roadmaps, stronger resumes, and stand-out portfolios.',
    description:
      'Explore realistic pathways across Software Engineering, Data Analytics, Data Science, Product, Consulting, and Core Engineering—plus guidance on MCA, MTech, MBA, or MS decisions without unrealistic placement guarantees.',
    topics: [
      'Data Analyst & SDE Roadmaps',
      'Fresher Resume Bullet Rewriting',
      'Portfolio Project Architecture',
      'MCA / MTech / MBA Decisions',
    ],
    prompts: [
      { label: '"Create a study plan for a Data Analyst job."', prompt: 'Create a study plan for a Data Analyst job.' },
      {
        label: '"How can I improve my resume as a fresher?"',
        prompt: 'How can I improve my resume as a fresher?',
      },
      {
        label: '"How can I prepare for campus placements?"',
        prompt: 'How can I prepare for campus placements?',
      },
    ],
  },
  {
    key: 'exam',
    num: '03',
    title: 'Exam Preparation',
    shortDesc: '7-day & 30-day semester revision plans, viva question banks & active-recall schedules.',
    badge: 'Pillar 03 · Exam Preparation',
    headline: 'Structure your semester revision with active recall and high-yield prioritization.',
    description:
      'Stop passive re-reading before exams. Generate structured 7-day or 30-day revision timetables across multiple subjects, practice lab and project viva defense questions, and drill technical interview question banks.',
    topics: [
      '7-Day & 30-Day Revision Plans',
      'Active Recall & Spaced Repetition',
      'Project & Lab Viva Defense',
      'Technical Interview Question Banks',
    ],
    prompts: [
      {
        label: '"Create a 7-day semester exam revision timetable for 5 subjects."',
        prompt: 'Create a 7-day semester exam revision timetable for 5 subjects using active recall.',
      },
      { label: '"Give me SQL interview questions."', prompt: 'Give me SQL interview questions.' },
      {
        label: '"Suggest projects for a Data Science portfolio."',
        prompt: 'Suggest projects for a Data Science portfolio.',
      },
    ],
  },
  {
    key: 'growth',
    num: '04',
    title: 'Personal Growth',
    shortDesc: 'English & Hinglish communication, interview confidence, daily routines & focus habits.',
    badge: 'Pillar 04 · Personal Growth',
    headline: 'Develop clear communication, interview poise, and sustainable daily study habits.',
    description:
      'Practice structuring your HR answers, Group Discussion (GD) points, and technical explanations in clear English or Hinglish, and build realistic daily study routines that eliminate procrastination.',
    topics: [
      'English & Hinglish Communication',
      'HR Interview & GD Strategy',
      'Time Blocking & Deep Work',
      'Overcoming Procrastination',
    ],
    prompts: [
      {
        label: '"How can I improve my English communication and confidence for HR interviews?"',
        prompt: 'How can I improve my English communication and confidence for HR interviews?',
      },
      {
        label: '"How can I build a productive daily study routine?"',
        prompt: 'How can I build a productive daily study routine and stop procrastinating?',
      },
      {
        label: '"How should I structure my \'Tell me about yourself\' answer?"',
        prompt: "How should I structure my 'Tell me about yourself' answer as a college student?",
      },
    ],
  },
  {
    key: 'wellbeing',
    num: '05',
    title: 'Student Wellbeing',
    shortDesc: 'Managing academic pressure, exam stress, overwhelm & healthy study-sleep balance.',
    badge: 'Pillar 05 · Student Wellbeing',
    headline: 'Navigate exam stress, placement anxiety, and burnout with empathetic, safe support.',
    description:
      'College semesters, exams, and career transitions can feel overwhelming. Get calm, practical workload-grounding strategies, sleep-study balance routines, and supportive perspective—with clear ethical boundaries that encourage professional campus counseling when needed.',
    topics: [
      'Exam & Placement Stress Relief',
      'Handling Rejection & Setbacks',
      'Healthy Study-Sleep Balance',
      'Safe Crisis & Counselor Guidance',
    ],
    prompts: [
      {
        label: '"I am feeling overwhelmed with exams and placement pressure."',
        prompt: 'I am feeling overwhelmed with exams and placement pressure. How can I manage stress?',
      },
      {
        label: '"How do I stay motivated after facing rejections in campus placements?"',
        prompt: 'How do I stay motivated after facing rejections in campus placements?',
      },
      {
        label: '"How can I balance coding practice, college attendance, and 7 hours of sleep?"',
        prompt: 'How can I balance coding practice, college attendance, and 7 hours of sleep without burning out?',
      },
    ],
  },
];
