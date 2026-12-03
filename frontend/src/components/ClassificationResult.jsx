function formatConfidence(confidence) {
  if (typeof confidence !== "number" || !Number.isFinite(confidence)) {
    return null;
  }
  return `${(confidence * 100).toFixed(1)}%`;
}

export default function ClassificationResult({ result, persistedRequestId }) {
  if (!result) {
    return null;
  }

  const ml = result.ml_classification;
  const predictedCategory =
    ml?.predicted_category || result.selected_service_category || "Unavailable";
  const classificationStatus = ml?.status || result.status || "unknown";
  const confidenceDisplay = formatConfidence(ml?.confidence);
  const secondaryCategories =
    Array.isArray(result.secondary_categories) && result.secondary_categories.length > 0
      ? result.secondary_categories
      : Array.isArray(ml?.secondary_categories)
        ? ml.secondary_categories
        : [];
  const clarificationMessage = result.clarification_reason || ml?.clarification_reason;

  const isReadyForMatching = Boolean(result.persisted && result.matching_allowed);
  const bannerVariant = isReadyForMatching
    ? "status-ready"
    : result.status === "out_of_scope"
      ? "status-out-of-scope"
      : "status-clarify";

  return (
    <section className={`card result-card ${bannerVariant}`} aria-live="polite">
      <div className="result-header">
        <div>
          <p className="eyebrow">Request Classification Result</p>
          <h2 className="result-title">{predictedCategory}</h2>
        </div>
        <span className={`status-badge ${bannerVariant}`}>{classificationStatus}</span>
      </div>

      <dl className="result-metrics">
        <div className="metric-item">
          <dt>Predicted Category</dt>
          <dd>{predictedCategory}</dd>
        </div>

        <div className="metric-item">
          <dt>Classification Status</dt>
          <dd>{classificationStatus}</dd>
        </div>

        {confidenceDisplay !== null && (
          <div className="metric-item">
            <dt>Confidence</dt>
            <dd>{confidenceDisplay}</dd>
          </div>
        )}

        {result.selected_service_category && (
          <div className="metric-item">
            <dt>Canonical Service Category</dt>
            <dd>
              {result.selected_service_category}
              {result.canonical_category_key ? ` (${result.canonical_category_key})` : ""}
            </dd>
          </div>
        )}
      </dl>

      {(result.requires_clarification || clarificationMessage) && (
        <div className="clarification-box">
          <h3>Clarification Required</h3>
          <p>
            {clarificationMessage ||
              "Your request needs additional clarification before matching with service professionals."}
          </p>
          {secondaryCategories.length > 0 && (
            <div className="secondary-tags">
              <span className="secondary-label">Related categories:</span>
              {secondaryCategories.map((cat) => (
                <span key={cat} className="tag-pill">
                  {cat}
                </span>
              ))}
            </div>
          )}
          {result.recommended_workflow === "customer_to_helper" && (
            <p className="workflow-note">
              This request looks like general helper assistance (`customer_to_helper`), which
              requires selecting a specific helper task rather than skilled trade matching.
            </p>
          )}
          {!result.matching_allowed && (
            <p className="matching-paused-note">
              Provider matching was not started because clarification or domain confirmation is
              required.
            </p>
          )}
        </div>
      )}

      {isReadyForMatching && persistedRequestId && (
        <div className="persisted-banner">
          <div>
            <strong>Request saved and ready for provider matching</strong>
            <p className="request-id-line">
              Retained Service Request ID: <code>{persistedRequestId}</code>
            </p>
          </div>
          <span className="next-step-pill">Ready for provider discovery</span>
        </div>
      )}
    </section>
  );
}
