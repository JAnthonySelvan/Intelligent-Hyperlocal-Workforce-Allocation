export default function StatCard({ label, value, hint = "", tone = "default" }) {
  return (
    <article className={`stat-card stat-card-${tone}`} data-testid="stat-card">
      <span className="stat-card-label">{label}</span>
      <strong className="stat-card-value">{value}</strong>
      {hint && <span className="stat-card-hint">{hint}</span>}
    </article>
  );
}
