import { useCallback, useEffect, useState } from "react";
import ClassificationResult from "../components/ClassificationResult";
import ProviderDiscoverySection from "../components/ProviderDiscoverySection";
import ServiceRequestForm from "../components/ServiceRequestForm";
import {
  fetchMatchingProviders,
  formatServiceRequestApiError,
  submitCustomerServiceRequest,
} from "../services/serviceRequestApi";

export default function ServiceRequestPage({ persistedRequestId, onRequestPersisted }) {
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [apiError, setApiError] = useState("");
  const [intakeResult, setIntakeResult] = useState(null);

  const [maxDistanceKm, setMaxDistanceKm] = useState(25);
  const [discoveryResult, setDiscoveryResult] = useState(null);
  const [isLoadingProviders, setIsLoadingProviders] = useState(false);
  const [discoveryError, setDiscoveryError] = useState("");

  const loadProviders = useCallback(async (requestId, radiusKm) => {
    if (!requestId) {
      return;
    }
    setIsLoadingProviders(true);
    setDiscoveryError("");
    try {
      const data = await fetchMatchingProviders(requestId, {
        maxDistanceKm: radiusKm,
      });
      setDiscoveryResult(data);
    } catch (error) {
      setDiscoveryResult(null);
      setDiscoveryError(formatServiceRequestApiError(error));
    } finally {
      setIsLoadingProviders(false);
    }
  }, []);

  useEffect(() => {
    if (
      persistedRequestId &&
      intakeResult?.persisted &&
      intakeResult?.matching_allowed
    ) {
      loadProviders(persistedRequestId, maxDistanceKm);
    }
  }, [persistedRequestId, intakeResult, maxDistanceKm, loadProviders]);

  const handleSubmitRequest = async (payload) => {
    setIsSubmitting(true);
    setApiError("");
    setDiscoveryResult(null);
    setDiscoveryError("");
    try {
      const result = await submitCustomerServiceRequest(payload);
      setIntakeResult(result);

      if (result.persisted && result.matching_allowed && result.service_request?.id) {
        onRequestPersisted?.(result.service_request.id, result);
      } else {
        onRequestPersisted?.(null, result);
      }
    } catch (error) {
      setIntakeResult(null);
      onRequestPersisted?.(null, null);
      setApiError(formatServiceRequestApiError(error));
    } finally {
      setIsSubmitting(false);
    }
  };

  const canDiscoverProviders = Boolean(
    persistedRequestId && intakeResult?.persisted && intakeResult?.matching_allowed
  );

  return (
    <main className="page-shell">
      <header className="app-header">
        <div className="header-inner">
          <div className="brand-row">
            <span className="brand-dot" aria-hidden="true" />
            <span className="brand-name">Hyperlocal Workforce Allocation</span>
          </div>
          <span className="env-pill">Customer Demo Workflow</span>
        </div>
      </header>

      <div className="content-container">
        <section className="hero-block">
          <h1 className="page-heading">Find the Right Service Professional</h1>
          <p className="page-subtitle">
            Describe your home repair or maintenance issue along with job timing and location so
            our classifier can match you with eligible nearby professionals.
          </p>
        </section>

        <ServiceRequestForm
          onSubmit={handleSubmitRequest}
          isSubmitting={isSubmitting}
          apiError={apiError}
        />

        <ClassificationResult
          result={intakeResult}
          persistedRequestId={persistedRequestId}
        />

        {canDiscoverProviders && (
          <ProviderDiscoverySection
            requestId={persistedRequestId}
            discoveryResult={discoveryResult}
            isLoading={isLoadingProviders}
            error={discoveryError}
            maxDistanceKm={maxDistanceKm}
            onDistanceChange={setMaxDistanceKm}
            onRetry={() => loadProviders(persistedRequestId, maxDistanceKm)}
          />
        )}
      </div>
    </main>
  );
}
