import React from 'react';

interface LoadingStateProps {
  id?: string;
  label: string;
}

export const LoadingState: React.FC<LoadingStateProps> = ({ id, label }) => {
  return (
    <div id={id} className="chat-typing" role="status" aria-label={label}>
      <span className="typing-dots" aria-hidden="true">
        <span></span>
        <span></span>
        <span></span>
      </span>
      <span>{label}</span>
    </div>
  );
};

export const SkeletonLines: React.FC<{ count?: number }> = ({ count = 3 }) => (
  <div className="skeleton-stack" aria-hidden="true">
    {Array.from({ length: count }).map((_, idx) => (
      <div
        key={idx}
        className="skeleton-line"
        style={{ width: idx === count - 1 ? '68%' : idx % 2 === 0 ? '100%' : '88%' }}
      />
    ))}
  </div>
);
