import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import ClassificationResult from "../components/ClassificationResult";
import PageHeader from "../components/PageHeader";
import ProviderDiscoverySection from "../components/ProviderDiscoverySection";
import ServiceRequestForm from "../components/ServiceRequestForm";
import StatusBadge from "../components/StatusBadge";
import {
  fetchMatchingProviders,
  formatServiceRequestApiError,
  submitCustomerServiceRequest,
} from "../services/serviceRequestApi";

export default function ServiceRequestPage({ persistedRequestId, onRequestPersisted }) {
  const [searchParams] = useSearchParams();
  const categoryHint = searchParams.get("category");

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
    <div className="content-container">
      <PageHeader
        eyebrow="Customer Service Request"
        title="Find the Right Service Professional"
        subtitle="Describe your home repair or maintenance issue along with job timing and location so Model 1 can classify it and match eligible nearby professionals."
        action={<StatusBadge tone="secondary">Live Classification + Discovery</StatusBadge>}
      />

      {categoryHint && (
        <div className="category-hint-banner" role="note">
          Selected catalog focus: <strong>{categoryHint}</strong> — describe your exact problem
          below so Model 1 verifies scope and matches compatible providers.
        </div>
      )}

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
  );
}
