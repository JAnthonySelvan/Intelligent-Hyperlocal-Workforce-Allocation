import ProviderCard from "./ProviderCard";

const RADIUS_OPTIONS = [5, 10, 25, 50, 100];

export default function ProviderDiscoverySection({
  requestId,
  discoveryResult,
  isLoading,
  error,
  maxDistanceKm,
  onDistanceChange,
  onRetry,
  onSelectProvider = null,
  selectingProviderId = null,
}) {
  if (!requestId) {
    return null;
  }

  const providers = Array.isArray(discoveryResult?.providers) ? discoveryResult.providers : [];
  const count =
    typeof discoveryResult?.matching_provider_count === "number"
      ? discoveryResult.matching_provider_count
      : providers.length;

  return (
    <section className="card discovery-card" aria-live="polite">
      <div className="discovery-header">
        <div>
          <p className="eyebrow">Matching Service Professionals</p>
          <h2 className="result-title">
            {discoveryResult?.selected_service_category
              ? `Eligible ${discoveryResult.selected_service_category} Providers`
              : "Eligible Nearby Providers"}
          </h2>
          <p className="helper-text">
            Filtered deterministically by canonical category, verification, availability, remaining
            workload, and bidirectional distance (ML ranking is not enabled yet).
          </p>
        </div>

        <div className="discovery-controls">
          <label className="radius-label" htmlFor="maxDistanceKm">
            Search radius
            <select
              id="maxDistanceKm"
              className="input-control radius-select"
              value={maxDistanceKm}
              onChange={(event) => onDistanceChange(Number(event.target.value))}
              disabled={isLoading}
            >
              {RADIUS_OPTIONS.map((km) => (
                <option key={km} value={km}>
                  Up to {km} km
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            className="btn-secondary"
            onClick={onRetry}
            disabled={isLoading}
          >
            {isLoading ? "Searching..." : "Refresh"}
          </button>
        </div>
      </div>

      {isLoading && (
        <div className="discovery-loading" role="status">
          Searching nearby eligible professionals for request <code>{requestId}</code>...
        </div>
      )}

      {!isLoading && error && (
        <div className="alert alert-error discovery-error" role="alert">
          <div>
            <strong>Could not load matching providers:</strong> {error}
          </div>
          <button type="button" className="btn-secondary" onClick={onRetry}>
            Try Again
          </button>
        </div>
      )}

      {!isLoading && !error && discoveryResult && count === 0 && (
        <div className="empty-discovery-state">
          <h3>No Eligible Providers Found</h3>
          <p>
            No verified, available providers with open capacity matched{" "}
            <strong>{discoveryResult.selected_service_category}</strong> within {maxDistanceKm} km
            of your location. Try expanding the search radius or adjusting your schedule.
          </p>
        </div>
      )}

      {!isLoading && !error && providers.length > 0 && (
        <>
          <p className="discovery-count">
            Showing <strong>{count}</strong> eligible professional
            {count === 1 ? "" : "s"} (ordered closest first):
          </p>
          <div className="providers-grid">
            {providers.map((provider) => (
              <ProviderCard
                key={provider.profile_id || provider.provider_id}
                provider={provider}
                onSelectProvider={onSelectProvider}
                selectingProviderId={selectingProviderId}
              />
            ))}
          </div>
        </>
      )}
    </section>
  );
}
