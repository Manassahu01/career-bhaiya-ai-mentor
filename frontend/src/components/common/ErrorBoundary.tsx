import React from 'react';
import { Icon } from './Icon';

interface ErrorBoundaryState {
  hasError: boolean;
}

export class ErrorBoundary extends React.Component<{ children: React.ReactNode }, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="error-boundary" role="alert">
          <Icon name="alert" size={24} />
          <h2>Something went wrong in the workspace view</h2>
          <p>Reload to reopen your workspace. Recent unsaved changes may need to be entered again.</p>
          <button
            type="button"
            className="btn btn--primary btn--sm"
            onClick={() => this.setState({ hasError: false })}
          >
            Recover view
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
