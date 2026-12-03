export default function EmptyState({ title, message, action = null }) {
  return (
    <div className="ui-empty-state">
      <h3 className="ui-empty-title">{title}</h3>
      <p className="ui-empty-message">{message}</p>
      {action && <div className="ui-empty-action">{action}</div>}
    </div>
  );
}
