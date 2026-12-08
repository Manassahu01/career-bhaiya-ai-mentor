import { render } from '@testing-library/react';
import { expect, it } from 'vitest';
import { MarkdownRenderer } from '../src/components/common/MarkdownRenderer';
import { normalizeMarkdownSpacing } from '../src/utils/markdown';

it('collapses blank and invisible-only line runs outside code fences', () => {
  const raw = 'Data Analyst.\r\n\r\n\r\nSecondly, SQL.\n\u200b\n&nbsp;\n<br>\n\nThirdly.\n\n```\na\n\n\nb\n```';
  expect(normalizeMarkdownSpacing(raw)).toBe('Data Analyst.\n\nSecondly, SQL.\n\nThirdly.\n\n```\na\n\n\nb\n```');
});

it('renders uneven blank-line runs as the same paragraphs as a single break', () => {
  const { container } = render(<MarkdownRenderer content={'One.\n\n\u200b\n\n\nTwo.'} />);
  const paragraphs = Array.from(container.querySelectorAll('p')).map(p => p.textContent);
  expect(paragraphs).toEqual(['One.', 'Two.']);
});
