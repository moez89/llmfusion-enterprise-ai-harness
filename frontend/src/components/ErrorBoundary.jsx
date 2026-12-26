import { Component } from 'react';

/* Guards a subtree so a single bad/partial message can never blank the whole chat.
   Renders a small inline fallback instead. */
export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error, info) {
    // Surface to the console for debugging; Sentry (if configured) also captures it.
    console.error('ErrorBoundary caught a render error:', error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        this.props.fallback ?? (
          <div className="errorboundary-fallback">
            Couldn’t render this message.
          </div>
        )
      );
    }
    return this.props.children;
  }
}
