import React from 'react';
import { Icon } from './Icon';

interface ErrorAlertProps {
  id?: string;
  textId?: string;
  retryId?: string;
  message: string | null;
  retryable?: boolean;
  onRetry?: () => void;
  variant?: 'bar' | 'stage';
}

export const ErrorAlert: React.FC<ErrorAlertProps> = ({
  id = 'chatError',
  textId = 'chatErrorText',
  retryId = 'chatRetry',
  message,
  retryable = false,
  onRetry,
  variant = 'bar',
}) => {
  const hasMessage = Boolean(message && message.trim().length > 0);

  if (variant === 'stage') {
    return (
      <div id={id} className="stage-error" role="alert" hidden={!hasMessage}>
        {hasMessage ? message : ''}
      </div>
    );
  }

  return (
    <div id={id} className="chat-error-bar" role="alert" hidden={!hasMessage}>
      <Icon name="alert" size={16} />
      <span id={textId} className="chat-error-bar__text">
        {hasMessage ? message : ''}
      </span>
      <button
        type="button"
        id={retryId}
        className="btn btn--sm btn--secondary"
        hidden={!hasMessage || !retryable}
        onClick={onRetry}
      >
        <Icon name="refresh" size={14} />
        Retry
      </button>
    </div>
  );
};
