import { useClipboard } from './useClipboard';
import React from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { MentorSourceReference } from '../../types';
import { highlightCodeTokens, normalizeMarkdownSpacing, safeMarkdownUrl } from '../../utils/markdown';
import { Icon } from './Icon';

interface MarkdownRendererProps {
  sourceLinksOnly?: boolean;
  content: string;
  webSources?: MentorSourceReference[];
}

function extractReactText(node: React.ReactNode): string {
  if (typeof node === 'string' || typeof node === 'number') {
    return String(node);
  }
  if (Array.isArray(node)) {
    return node.map(extractReactText).join('');
  }
  if (React.isValidElement<{ children?: React.ReactNode }>(node)) {
    return extractReactText(node.props.children);
  }
  return '';
}

function renderInlineCitations(
  node: React.ReactNode,
  citationByIndex: Map<number, MentorSourceReference>,
  verifiedOnly = false
): React.ReactNode {
  if (!verifiedOnly && citationByIndex.size === 0) return node;
  if (typeof node === 'string') {
    const parts = node.split(/(\[\d+\])/g);
    if (parts.length === 1) return node;
    return parts.map((part, idx) => {
      const m = /^\[(\d+)\]$/.exec(part);
      if (!m) return part;
      const num = Number(m[1]);
      const src = citationByIndex.get(num);
      const safeHref = src?.url ? safeMarkdownUrl(src.url) : '';
      if (!src || !safeHref) return verifiedOnly ? ' [source unavailable]' : part;
      return (
        <a
          key={`cit-${num}-${idx}`}
          href={safeHref}
          target="_blank"
          rel="noopener noreferrer"
          className="md-citation-badge"
          title={`${src.title}${src.domain ? ` (${src.domain})` : ''}`}
        >
          [{num}]
        </a>
      );
    });
  }
  if (Array.isArray(node)) {
    return node.map((child, i) => (
      <React.Fragment key={i}>{renderInlineCitations(child, citationByIndex, verifiedOnly)}</React.Fragment>
    ));
  }
  return node;
}

const CodeBlockWithCopy: React.FC<{ lang: string; code: string }> = ({ lang, code }) => {
  const {copy,copiedId,copyError} = useClipboard();
  const copied = copiedId === 'code';
  const handleCopy = () => copy(code, 'code');
  return (
    <div className="md-code-block">
      <div className="md-code-header">
        <span className="md-code-lang">{lang || 'code'}</span>
        <button
          type="button"
          className="md-copy-btn"
          aria-label={copied ? 'Code copied' : `Copy ${lang || 'code'} snippet`}
          onClick={handleCopy}
        >
          <Icon name={copied ? 'check' : 'copy'} size={13} />
          <span>{copyError ? 'Select code to copy' : copied ? 'Copied!' : 'Copy code'}</span>
        </button>
      </div>
      <pre tabIndex={0}>
        <code>{highlightCodeTokens(code)}</code>
      </pre>
    </div>
  );
};

export const MarkdownRenderer: React.FC<MarkdownRendererProps> = ({ content, webSources = [], sourceLinksOnly = false }) => {
  const normalized = normalizeMarkdownSpacing(content);
  const citationByIndex = new Map<number, MentorSourceReference>();
  for (const src of webSources) {
    if (typeof src.citation_index === 'number' && src.url) {
      citationByIndex.set(src.citation_index, src);
    }
  }

  return (
    <div className="md-body">
      <ReactMarkdown
        disallowedElements={['img']}
        remarkPlugins={[remarkGfm]}
        urlTransform={url => safeMarkdownUrl(url)}
        components={{
          a: ({ href, children }) => {
            const safeHref = safeMarkdownUrl(href || '');
            if (!safeHref || (sourceLinksOnly && !webSources.some(source => source.url === safeHref))) {
              return <span className="md-blocked-link">{children}</span>;
            }
            return (
              <a href={safeHref} target="_blank" rel="noopener noreferrer">
                {children}
              </a>
            );
          },
          p: ({ children }) => <p>{renderInlineCitations(children, citationByIndex, sourceLinksOnly)}</p>,
          li: ({ children }) => <li>{renderInlineCitations(children, citationByIndex, sourceLinksOnly)}</li>,
          td: ({ children }) => <td>{renderInlineCitations(children, citationByIndex, sourceLinksOnly)}</td>,
          blockquote: ({ children }) => (
            <blockquote>{renderInlineCitations(children, citationByIndex, sourceLinksOnly)}</blockquote>
          ),
          pre: ({ children }) => {
            const firstChild = Array.isArray(children) ? children[0] : children;
            let lang = 'code';
            let rawCode = '';
            if (React.isValidElement<{ className?: string; children?: React.ReactNode }>(firstChild)) {
              const cls = firstChild.props.className || '';
              const match = /language-([a-zA-Z0-9_+#.-]+)/.exec(cls);
              if (match?.[1]) {
                lang = match[1];
              }
              rawCode = extractReactText(firstChild.props.children).replace(/\n$/, '');
            } else {
              rawCode = extractReactText(children).replace(/\n$/, '');
            }
            return <CodeBlockWithCopy lang={lang} code={rawCode} />;
          },
          code: ({ className, children, ...props }) => {
            if (className && /language-/.test(className)) {
              return (
                <code className={className} {...props}>
                  {children}
                </code>
              );
            }
            return (
              <code className="md-inline-code" {...props}>
                {children}
              </code>
            );
          },
          table: ({ children }) => (
            <div className="md-table-wrap">
              <table className="md-table">{children}</table>
            </div>
          ),
        }}
      >
        {normalized}
      </ReactMarkdown>
    </div>
  );
};
