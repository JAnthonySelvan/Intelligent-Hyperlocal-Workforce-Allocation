export default function ErrorMessage({ title = "Something went wrong", message, onRetry = null }) {
  if (!message) {
    return null;
  }

  return (
    <div className="alert alert-error ui-error-box" role="alert">
      <div className="ui-error-copy">
        <strong>{title}:</strong> {message}
      </div>
      {typeof onRetry === "function" && (
        <button type="button" className="btn-secondary" onClick={onRetry}>
          Try Again
        </button>
      )}
    </div>
  );
}
