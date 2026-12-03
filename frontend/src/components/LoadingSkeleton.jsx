export default function LoadingSkeleton({
  count = 3,
  columnsClass = "categories-grid",
  label = "Loading content...",
}) {
  const items = Array.from({ length: count }, (_, idx) => idx);

  return (
    <div className={columnsClass} role="status" aria-label={label}>
      {items.map((idx) => (
        <div key={idx} className="skeleton-card" aria-hidden="true">
          <div className="skeleton-line skeleton-icon" />
          <div className="skeleton-line skeleton-title" />
          <div className="skeleton-line skeleton-text" />
          <div className="skeleton-line skeleton-text short" />
        </div>
      ))}
    </div>
  );
}
