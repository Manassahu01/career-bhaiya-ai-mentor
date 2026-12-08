import React from 'react';

export function safeMarkdownUrl(rawUrl: string): string {
  const trimmed = String(rawUrl || '').trim();
  if (!trimmed) return '';
  if (/^(https?:\/\/|mailto:)/i.test(trimmed)) {
    return trimmed;
  }
  return '';
}

const INVISIBLE_ONLY_LINE = /^(?:[\s\u00a0\u200b-\u200d\u2060\ufeff]|&nbsp;|<br\s*\/?>)*$/i;
const FENCE_LINE = /^\s*(```|~~~)/;

// Streamed replies can contain runs of blank or invisible-only lines that react-markdown turns into empty paragraphs.
export function normalizeMarkdownSpacing(raw: string): string {
  const lines = String(raw ?? '').replace(/\r\n?/g, '\n').split('\n');
  const out: string[] = [];
  let inFence = false;
  for (const line of lines) {
    if (FENCE_LINE.test(line)) {
      inFence = !inFence;
      out.push(line);
    } else if (!inFence && INVISIBLE_ONLY_LINE.test(line)) {
      if (out.length > 0 && out[out.length - 1] !== '') out.push('');
    } else {
      out.push(line);
    }
  }
  return out.join('\n').trim();
}

const KEYWORD_REGEX =
  /(\/\/[^\n]*|#[^\n]*|--[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\b(?:def|class|return|import|from|if|elif|else|for|while|try|except|finally|with|as|pass|break|continue|lambda|yield|async|await|True|False|None|SELECT|FROM|WHERE|JOIN|LEFT|RIGHT|INNER|OUTER|ON|GROUP|BY|ORDER|HAVING|LIMIT|INSERT|UPDATE|DELETE|CREATE|TABLE|AS|AND|OR|NOT|NULL|DISTINCT|COUNT|AVG|SUM|MIN|MAX|const|let|var|function|export|default|interface|type|public|private|protected|static|void|int|double|float|boolean|char|String|new|this|super)\b|\b\d+(?:\.\d+)?\b)/g;

export function highlightCodeTokens(code: string): React.ReactNode[] {
  const nodes: React.ReactNode[] = [];
  let lastIdx = 0;
  let match: RegExpExecArray | null;
  const re = new RegExp(KEYWORD_REGEX.source, 'g');
  while ((match = re.exec(code)) !== null) {
    if (match.index > lastIdx) {
      nodes.push(code.slice(lastIdx, match.index));
    }
    const tok = match[0];
    let cls = 'syn-kw';
    if (tok.startsWith('//') || tok.startsWith('#') || tok.startsWith('--')) {
      cls = 'syn-cmt';
    } else if (tok.startsWith('"') || tok.startsWith("'")) {
      cls = 'syn-str';
    } else if (/^\d/.test(tok)) {
      cls = 'syn-num';
    }
    nodes.push(
      React.createElement('span', { key: `${match.index}-${tok.slice(0, 6)}`, className: cls }, tok)
    );
    lastIdx = re.lastIndex;
  }
  if (lastIdx < code.length) {
    nodes.push(code.slice(lastIdx));
  }
  return nodes;
}

export function parseInlineMarkdown(raw: string): React.ReactNode[] {
  const str = String(raw ?? '');
  const tokenRe = /(`[^`\n]+`|\*\*[^*\n]+\*\*|__[^_\n]+__|\*[^*\n]+\*|_[^_\n]+_|\[[^\]]+\]\([^)\s]+\))/g;
  const out: React.ReactNode[] = [];
  let lastIdx = 0;
  let match: RegExpExecArray | null;

  while ((match = tokenRe.exec(str)) !== null) {
    if (match.index > lastIdx) {
      out.push(str.slice(lastIdx, match.index));
    }
    const tok = match[0];
    const key = `inline-${match.index}`;
    if (tok.startsWith('`') && tok.endsWith('`') && tok.length >= 2) {
      out.push(React.createElement('code', { key, className: 'md-inline-code' }, tok.slice(1, -1)));
    } else if ((tok.startsWith('**') && tok.endsWith('**')) || (tok.startsWith('__') && tok.endsWith('__'))) {
      out.push(React.createElement('strong', { key }, tok.slice(2, -2)));
    } else if ((tok.startsWith('*') && tok.endsWith('*')) || (tok.startsWith('_') && tok.endsWith('_'))) {
      out.push(React.createElement('em', { key }, tok.slice(1, -1)));
    } else if (tok.startsWith('[')) {
      const closeBracket = tok.indexOf('](');
      const label = tok.slice(1, closeBracket);
      const url = tok.slice(closeBracket + 2, -1).trim();
      if (/^https?:\/\//i.test(url)) {
        out.push(
          React.createElement('a', { key, href: url, target: '_blank', rel: 'noopener noreferrer' }, label)
        );
      } else {
        out.push(tok);
      }
    } else {
      out.push(tok);
    }
    lastIdx = tokenRe.lastIndex;
  }
  if (lastIdx < str.length) {
    out.push(str.slice(lastIdx));
  }
  return out;
}
