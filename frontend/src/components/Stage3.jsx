import ReactMarkdown from 'react-markdown';
import './Stage3.css';

export default function Stage3({ finalResponse, streaming = false, onDownload }) {
  if (!finalResponse) {
    return null;
  }

  const model = finalResponse.model || '';
  const chairmanLabel = model
    ? `Chairman: ${model.split('/')[1] || model}`
    : 'Chairman';

  return (
    <div className="stage stage3">
      <div className="stage3-header">
        <h3 className="stage-title">
          Stage 3: Final Council Answer{streaming ? ' (live)' : ''}
        </h3>
        {onDownload && (
          <button
            data-testid="stage3-download"
            type="button"
            className="cr-btn cr-btn-primary stage3-download-btn"
            onClick={onDownload}
          >
            Download (.md)
          </button>
        )}
      </div>
      <div className="final-response">
        <div className="chairman-label">{chairmanLabel}</div>
        {streaming ? (
          <div className="final-text streaming-text">
            {finalResponse.response}
            <span className="streaming-cursor" aria-hidden="true" />
          </div>
        ) : (
          <div className="final-text markdown-content">
            <ReactMarkdown>{finalResponse.response}</ReactMarkdown>
          </div>
        )}
      </div>
    </div>
  );
}
