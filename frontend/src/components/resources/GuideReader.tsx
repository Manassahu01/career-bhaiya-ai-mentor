import React, { useEffect, useState } from 'react';
import { requestJson } from '../../services/apiClient';
import { MarkdownRenderer } from '../common/MarkdownRenderer';

export function GuideReader({ id }: { id: string }) {
  const [body, setBody] = useState<string | null>(null);
  const [retry, setRetry] = useState(0);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    setFailed(false);
    setBody(null);
    requestJson<{ body: string }>('/api/knowledge/' + encodeURIComponent(id), {
      signal: controller.signal,
    }).then((result) => {
      if (controller.signal.aborted) return;
      if (result.ok && result.data?.body) setBody(result.data.body);
      else setFailed(true);
    });
    return () => controller.abort();
  }, [id, retry]);
  if (failed)
    return (
      <p role="alert">
        This guide could not load.{' '}
        <button className="btn btn--quiet" onClick={() => setRetry((n) => n + 1)}>
          Retry
        </button>
      </p>
    );
  return body ? (
    <div className="guide-reading">
      <MarkdownRenderer content={body} />
      {id.includes('programming') && (
        <a
          href="https://developer.mozilla.org/en-US/docs/Learn_web_development"
          target="_blank"
          rel="noopener noreferrer"
        >
          Further reading · MDN Learn web development ↗
        </a>
      )}
      {id === 'kb-skills-roadmap' && (
        <a
          href="https://www.postgresql.org/docs/current/tutorial.html"
          target="_blank"
          rel="noopener noreferrer"
        >
          Practice SQL · PostgreSQL tutorial ↗
        </a>
      )}
    </div>
  ) : (
    <p role="status">Opening guide…</p>
  );
}
