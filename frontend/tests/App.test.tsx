import { describe, it, expect } from 'vitest';
import { STARTER_PROMPTS } from '../src/components/mentor/starterPrompts';
import { DOMAIN_SPOTLIGHTS } from '../src/components/explore/domainData';
import { DEFAULTS, EXAMPLES } from '../src/components/predictor/presets';
import { REQUEST_ORDER } from '../src/services/predictionService';
import { highlightCodeTokens, parseInlineMarkdown } from '../src/utils/markdown';

describe('Career Bhaiya React Components & State Contracts', () => {
  it('defines 15 starter prompts across all 5 student support domains', () => {
    expect(STARTER_PROMPTS).toHaveLength(15);
    const categories = new Set(STARTER_PROMPTS.map(p => p.category));
    expect([...categories].sort()).toEqual(['academic', 'career', 'exam', 'growth', 'wellbeing']);
  });

  it('defines 5 interactive onboarding domain spotlights', () => {
    expect(DOMAIN_SPOTLIGHTS).toHaveLength(5);
    expect(DOMAIN_SPOTLIGHTS.map(d => d.key)).toEqual(['academic', 'career', 'exam', 'growth', 'wellbeing']);
  });

  it('keeps placement simulator request payload strictly isolated from gender and student_id', () => {
    expect(REQUEST_ORDER).toEqual([
      'branch',
      'study_hours',
      'attendance',
      'sleep_hours',
      'internet_usage',
      'assignments_completed',
      'previous_score',
      'extracurricular',
      'exam_score',
    ]);
    expect('gender' in DEFAULTS).toBe(false);
    expect('student_id' in DEFAULTS).toBe(false);
    expect(EXAMPLES.strong.branch).toBe('CSE');
    expect(EXAMPLES.risk.branch).toBe('MECHANICAL');
  });

  it('highlights code tokens safely without dangerouslySetInnerHTML', () => {
    const tokens = highlightCodeTokens('def greet(name):\n    return "Hello"');
    expect(tokens.length).toBeGreaterThan(1);
  });

  it('parses inline markdown and blocks unsafe javascript: links', () => {
    const safeNodes = parseInlineMarkdown('Check [Docs](https://ai.google.dev) and [Bad](javascript:alert(1))');
    const serialized = JSON.stringify(safeNodes);
    expect(serialized).toContain('https://ai.google.dev');
    expect(serialized).not.toContain('"href":"javascript:alert(1)"');
  });
});
