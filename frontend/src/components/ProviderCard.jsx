function formatRating(ratingAverage, ratingCount) {
  if (typeof ratingAverage === "number" && Number.isFinite(ratingAverage) && ratingCount > 0) {
    return `${ratingAverage.toFixed(1)} / 5 (${ratingCount} ${ratingCount === 1 ? "review" : "reviews"})`;
  }
  return "No ratings yet";
}

function formatDistance(distanceKm) {
  if (typeof distanceKm !== "number" || !Number.isFinite(distanceKm)) {
    return "Distance unavailable";
  }
  return `${distanceKm.toFixed(1)} km away`;
}

export default function ProviderCard({
  provider,
  onSelectProvider = null,
  selectingProviderId = null,
}) {
  const isSelecting = selectingProviderId === provider.provider_id;
  const locationText = provider.locality
    ? `${provider.locality}, ${provider.city}`
    : provider.city;
  const ratingText = formatRating(provider.rating_average, provider.rating_count);
  const isUnrated =
    typeof provider.rating_average !== "number" || provider.rating_count === 0;
  const skills = Array.isArray(provider.relevant_skills) ? provider.relevant_skills : [];

  return (
    <article className="provider-card" data-testid="provider-card">
      <div className="provider-card-header">
        <div>
          <h3 className="provider-name">{provider.display_name}</h3>
          <p className="provider-area">
            {locationText} · {provider.location_zone}
          </p>
        </div>
        <div className="provider-badges">
          <span className="pill pill-verified">
            {provider.verification_status === "verified"
              ? "Verified"
              : provider.verification_status}
          </span>
          <span
            className={`pill ${
              provider.is_available ? "pill-available" : "pill-unavailable"
            }`}
          >
            {provider.is_available ? "Available" : "Unavailable"}
          </span>
        </div>
      </div>

      {provider.bio && <p className="provider-bio">{provider.bio}</p>}

      <dl className="provider-stats">
        <div className="stat-box">
          <dt>Distance</dt>
          <dd>{formatDistance(provider.distance_km)}</dd>
        </div>
        <div className="stat-box">
          <dt>Experience</dt>
          <dd>{provider.experience_years} yrs</dd>
        </div>
        <div className="stat-box">
          <dt>Rating</dt>
          <dd className={isUnrated ? "muted-value" : undefined}>{ratingText}</dd>
        </div>
        <div className="stat-box">
          <dt>Capacity & Radius</dt>
          <dd>
            {provider.remaining_capacity} slot{provider.remaining_capacity === 1 ? "" : "s"} open ·{" "}
            {provider.service_radius_km} km radius
          </dd>
        </div>
      </dl>

      {skills.length > 0 && (
        <div className="skills-block">
          <span className="skills-heading">Relevant skills</span>
          <div className="skills-list">
            {skills.map((skill) => (
              <span key={skill} className="skill-chip">
                {skill}
              </span>
            ))}
          </div>
        </div>
      )}

      <div className="provider-footer">
        <span className="footer-meta">
          Primary trade: <strong>{provider.primary_category_key}</strong>
        </span>
        <span className="footer-meta">
          Completed jobs: <strong>{provider.completed_jobs_count}</strong>
        </span>
      </div>

      {typeof onSelectProvider === "function" && (
        <div className="provider-select-action">
          <button
            type="button"
            className="btn-primary provider-book-btn"
            disabled={isSelecting || !provider.is_available}
            onClick={() => onSelectProvider(provider)}
          >
            {isSelecting ? "Submitting Selection..." : "Select Provider"}
          </button>
        </div>
      )}
    </article>
  );
}
