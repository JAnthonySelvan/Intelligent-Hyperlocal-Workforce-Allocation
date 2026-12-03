import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import ClassificationResult from "../components/ClassificationResult";
import EmptyState from "../components/EmptyState";
import ErrorMessage from "../components/ErrorMessage";
import PageHeader from "../components/PageHeader";
import ProviderDiscoverySection from "../components/ProviderDiscoverySection";
import ServiceRequestForm from "../components/ServiceRequestForm";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { createBooking } from "../services/bookingApi";
import { getDashboardPathForRole } from "../services/authApi";
import {
  fetchMatchingProviders,
  formatServiceRequestApiError,
  requestPriceEstimate,
  submitCustomerServiceRequest,
} from "../services/serviceRequestApi";

export default function ServiceRequestPage({
  persistedRequestId,
  onRequestPersisted,
  embedded = false,
  onBookingCreated = null,
}) {
  const [searchParams] = useSearchParams();
  const categoryHint = searchParams.get("category");
  const { isAuthenticated, isAuthLoading, user } = useAuth();

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [apiError, setApiError] = useState("");
  const [intakeResult, setIntakeResult] = useState(null);

  const [maxDistanceKm, setMaxDistanceKm] = useState(25);
  const [discoveryResult, setDiscoveryResult] = useState(null);
  const [isLoadingProviders, setIsLoadingProviders] = useState(false);
  const [discoveryError, setDiscoveryError] = useState("");

  const [selectingProviderId, setSelectingProviderId] = useState(null);
  const [bookingError, setBookingError] = useState("");
  const [createdBooking, setCreatedBooking] = useState(null);

  const [priceEstimate, setPriceEstimate] = useState(null);
  const [estimatingPrice, setEstimatingPrice] = useState(false);
  const [priceError, setPriceError] = useState("");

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
    setBookingError("");
    setCreatedBooking(null);
    setPriceEstimate(null);
    setPriceError("");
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

  const handleEstimatePrice = async () => {
    const req = intakeResult?.service_request;
    if (!req) return;
    setEstimatingPrice(true);
    setPriceError("");
    try {
      const est = await requestPriceEstimate({
        workflow_type: "customer_to_provider",
        service_category: req.canonical_category_key || req.selected_service_category,
        task_complexity: req.task_complexity || "Medium",
        expected_duration_hours: Number(req.expected_duration_hours) || 2,
        urgency: req.urgency || "Normal",
        location_zone: req.address?.location_zone || "Urban",
        material_required: Boolean(req.material_required),
      });
      setPriceEstimate(est);
    } catch (error) {
      setPriceEstimate(null);
      setPriceError(formatServiceRequestApiError(error));
    } finally {
      setEstimatingPrice(false);
    }
  };

  const handleSelectProvider = async (provider) => {
    if (!persistedRequestId || createdBooking) return;
    setSelectingProviderId(provider.provider_id);
    setBookingError("");
    try {
      const booking = await createBooking({
        service_request_id: persistedRequestId,
        worker_id: provider.provider_id,
        worker_profile_id: provider.profile_id,
        idempotency_key: `c2p-${persistedRequestId}-${provider.provider_id}`,
      });
      setCreatedBooking(booking);
      onBookingCreated?.(booking);
    } catch (error) {
      setBookingError(formatServiceRequestApiError(error));
    } finally {
      setSelectingProviderId(null);
    }
  };

  const canDiscoverProviders = Boolean(
    persistedRequestId && intakeResult?.persisted && intakeResult?.matching_allowed
  );
  const canSubmitAsCustomer = Boolean(
    !isAuthLoading && isAuthenticated && user?.role === "customer"
  );

  const innerContent = (
    <>
      {!embedded && (
        <PageHeader
          eyebrow="Customer Service Request"
          title="Find the Right Service Professional"
          subtitle="Describe your home repair or maintenance issue along with job timing and location so Model 1 can classify it and match eligible nearby professionals."
          action={<StatusBadge tone="secondary">Live Classification + Discovery</StatusBadge>}
        />
      )}

      {categoryHint && (
        <div className="category-hint-banner" role="note">
          Selected catalog focus: <strong>{categoryHint}</strong> — describe your exact problem
          below so Model 1 verifies scope and matches compatible providers.
        </div>
      )}

      {!isAuthLoading && !isAuthenticated && (
        <EmptyState
          title="Sign In Required to Submit Service Requests"
          message="Request creation and nearby provider discovery require an authenticated Customer session so your requests and matches remain protected."
          action={
            <div className="auth-gate-actions">
              <Link to="/login" className="btn-primary">
                Customer Sign In
              </Link>
              <Link to="/register" className="btn-outline-navy">
                Create Customer Account
              </Link>
            </div>
          }
        />
      )}

      {!isAuthLoading && isAuthenticated && user && user.role !== "customer" && (
        <EmptyState
          title="Customer Account Required"
          message={`You are currently signed in as a ${user.role}. Creating customer service requests requires a customer account.`}
          action={
            <Link to={getDashboardPathForRole(user.role)} className="btn-primary">
              Go to Your Dashboard
            </Link>
          }
        />
      )}

      {canSubmitAsCustomer && (
        <>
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
            <section className="card record-row-card" aria-label="Advisory price estimation">
              <div className="record-row-top">
                <div>
                  <h3 className="category-card-title">Advisory Cost Estimate (ML Model 4)</h3>
                  <p className="provider-area">
                    Preview a synthetic XGBoost Regressor INR estimate for planning before selecting a provider.
                  </p>
                </div>
                <button
                  type="button"
                  className="btn-secondary"
                  disabled={estimatingPrice}
                  onClick={handleEstimatePrice}
                >
                  {estimatingPrice ? "Estimating..." : "Get Advisory Price Estimate"}
                </button>
              </div>
              {priceError && <p className="field-error">{priceError}</p>}
              {priceEstimate && (
                <div className="category-hint-banner" role="status">
                  <strong>
                    Estimated {priceEstimate.currency} {priceEstimate.estimated_price}
                  </strong>{" "}
                  ({priceEstimate.service_category_label} · {priceEstimate.model}) —{" "}
                  <span>{priceEstimate.research_note}</span>
                </div>
              )}
            </section>
          )}

          {bookingError && (
            <ErrorMessage
              title="Provider Selection Could Not Complete"
              message={bookingError}
            />
          )}

          {createdBooking && (
            <div className="persisted-banner" role="status">
              <div>
                <strong>
                  Booking {createdBooking.booking_code} Created (Pending Provider Acceptance)
                </strong>
                <p className="request-id-line">
                  The service provider will now see your request in their Incoming Requests queue.
                </p>
              </div>
              {!embedded && (
                <Link to="/customer/dashboard" className="btn-secondary">
                  View My Bookings
                </Link>
              )}
            </div>
          )}

          {canDiscoverProviders && (
            <ProviderDiscoverySection
              requestId={persistedRequestId}
              discoveryResult={discoveryResult}
              isLoading={isLoadingProviders}
              error={discoveryError}
              maxDistanceKm={maxDistanceKm}
              onDistanceChange={setMaxDistanceKm}
              onRetry={() => loadProviders(persistedRequestId, maxDistanceKm)}
              onSelectProvider={createdBooking ? null : handleSelectProvider}
              selectingProviderId={selectingProviderId}
            />
          )}
        </>
      )}
    </>
  );

  if (embedded) {
    return innerContent;
  }

  return <div className="content-container">{innerContent}</div>;
}
