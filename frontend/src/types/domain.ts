export type WorkspaceView =
  | 'overview'
  | 'mentor'
  | 'explore'
  | 'roadmap'
  | 'resources'
  | 'simulator'
  | 'saved'
  | 'settings';

export type SupportDomainKey = 'academic' | 'career' | 'exam' | 'growth' | 'wellbeing';

export interface DomainSpotlight {
  key: SupportDomainKey;
  num: string;
  title: string;
  shortDesc: string;
  badge: string;
  headline: string;
  description: string;
  topics: string[];
  prompts: { label: string; prompt: string }[];
}
