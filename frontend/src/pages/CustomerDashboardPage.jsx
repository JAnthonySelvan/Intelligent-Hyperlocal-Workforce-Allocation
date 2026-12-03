import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import BookingCard from "../components/BookingCard";
import EmptyState from "../components/EmptyState";
import ErrorMessage from "../components/ErrorMessage";
import HelperHiringSection from "../components/HelperHiringSection";
import LoadingSkeleton from "../components/LoadingSkeleton";
import PageHeader from "../components/PageHeader";
import ProviderDiscoverySection from "../components/ProviderDiscoverySection";
import ServiceCategoryCard from "../components/ServiceCategoryCard";
import Sidebar from "../components/Sidebar";
import StatCard from "../components/StatCard";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import {
  createBooking,
  fetchMyBookings,
  fetchMyNotifications,
  fetchMyReviews,
  markNotificationRead,
  performBookingAction,
  submitBookingReview,
} from "../services/bookingApi";
import {
  fetchCustomerRequests,
  fetchCustomerSummary,
  updateCustomerProfile,
} from "../services/dashboardApi";
import { fetchServiceCategories } from "../services/serviceCategoryApi";
import {
  fetchMatchingProviders,
  formatServiceRequestApiError,
} from "../services/serviceRequestApi";
import ServiceRequestPage from "./ServiceRequestPage";

const CUSTOMER_TABS = [
  { key: "overview", label: "Overview" },
  { key: "find-services", label: "Find Services" },
  { key: "helpers", label: "Book Helpers" },
  { key: "requests", label: "My Requests" },
  { key: "bookings", label: "My Bookings" },
  { key: "messages", label: "Messages" },
  { key: "reviews", label: "Reviews" },
  { key: "profile", label: "My Profile" },
];

export default function CustomerDashboardPage() {
  const { user, logout, refreshSession } = useAuth();
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState("overview");
  const [summary, setSummary] = useState(null);
  const [requests, setRequests] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [categories, setCategories] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [reviews, setReviews] = useState([]);

  const [isLoading, setIsLoading] = useState(true);
  const [dashboardError, setDashboardError] = useState("");
  const [actionMessage, setActionMessage] = useState("");

  // Find Services state
  const [persistedRequestId, setPersistedRequestId] = useState(null);

  // My Requests inline discovery drawer
  const [discoverReqId, setDiscoverReqId] = useState(null);
  const [inlineProviders, setInlineProviders] = useState(null);
  const [inlineLoading, setInlineLoading] = useState(false);
  const [inlineError, setInlineError] = useState("");
  const [inlineRadiusKm, setInlineRadiusKm] = useState(25);
  const [selectingWorkerId, setSelectingWorkerId] = useState(null);

  // Bookings & review state
  const [busyBookingId, setBusyBookingId] = useState(null);
  const [reviewBooking, setReviewBooking] = useState(null);
  const [reviewRating, setReviewRating] = useState("5");
  const [reviewComment, setReviewComment] = useState("");
  const [isSubmittingReview, setIsSubmittingReview] = useState(false);

  // Profile form state
  const [profileName, setProfileName] = useState(user?.full_name || "");
  const [profilePhone, setProfilePhone] = useState(user?.phone || "");
  const [profileSaving, setProfileSaving] = useState(false);

  useEffect(() => {
    setProfileName(user?.full_name || "");
    setProfilePhone(user?.phone || "");
  }, [user]);

  const loadDashboard = useCallback(async () => {
    setIsLoading(true);
    setDashboardError("");
    try {
      const [sumData, reqData, bookData, catData, notifData, revData] = await Promise.all([
        fetchCustomerSummary(),
        fetchCustomerRequests(),
        fetchMyBookings(),
        fetchServiceCategories({ workerType: "service_provider" }),
        fetchMyNotifications(),
        fetchMyReviews(),
      ]);
      setSummary(sumData);
      setRequests(Array.isArray(reqData) ? reqData : []);
      setBookings(Array.isArray(bookData) ? bookData : []);
      setCategories(Array.isArray(catData?.categories) ? catData.categories : []);
      setNotifications(Array.isArray(notifData) ? notifData : []);
      setReviews(Array.isArray(revData) ? revData : []);
    } catch (err) {
      setDashboardError(formatServiceRequestApiError(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const handleOpenInlineDiscovery = useCallback(
    async (requestId, radiusKm = inlineRadiusKm) => {
      setDiscoverReqId(requestId);
      setInlineLoading(true);
      setInlineError("");
      try {
        const res = await fetchMatchingProviders(requestId, { maxDistanceKm: radiusKm });
        setInlineProviders(res);
      } catch (err) {
        setInlineProviders(null);
        setInlineError(formatServiceRequestApiError(err));
      } finally {
        setInlineLoading(false);
      }
    },
    [inlineRadiusKm]
  );

  const handleInlineSelectProvider = async (provider) => {
    if (!discoverReqId) return;
    setSelectingWorkerId(provider.provider_id);
    setDashboardError("");
    setActionMessage("");
    try {
      const bk = await createBooking({
        service_request_id: discoverReqId,
        worker_id: provider.provider_id,
        worker_profile_id: provider.profile_id,
        idempotency_key: `c2p-${discoverReqId}-${provider.provider_id}`,
      });
      setActionMessage(`Booking ${bk.booking_code} created cleanly.`);
      setDiscoverReqId(null);
      await loadDashboard();
      setActiveTab("bookings");
    } catch (err) {
      setDashboardError(formatServiceRequestApiError(err));
    } finally {
      setSelectingWorkerId(null);
    }
  };

  const handleBookingAction = async (bookingId, action) => {
    setBusyBookingId(bookingId);
    setDashboardError("");
    setActionMessage("");
    try {
      const updated = await performBookingAction(bookingId, action);
      setActionMessage(`Booking ${updated.booking_code} updated to ${updated.status}.`);
      await loadDashboard();
    } catch (err) {
      setDashboardError(formatServiceRequestApiError(err));
    } finally {
      setBusyBookingId(null);
    }
  };

  const handleSubmitReview = async (event) => {
    event.preventDefault();
    if (!reviewBooking) return;
    setIsSubmittingReview(true);
    setDashboardError("");
    try {
      await submitBookingReview({
        booking_id: reviewBooking.id,
        rating: Number(reviewRating),
        comment: reviewComment.trim() || null,
        tags: [],
      });
      setActionMessage(`Review submitted for booking ${reviewBooking.booking_code}.`);
      setReviewBooking(null);
      setReviewComment("");
      await loadDashboard();
    } catch (err) {
      setDashboardError(formatServiceRequestApiError(err));
    } finally {
      setIsSubmittingReview(false);
    }
  };

  const handleSaveProfile = async (event) => {
    event.preventDefault();
    setProfileSaving(true);
    setDashboardError("");
    setActionMessage("");
    try {
      await updateCustomerProfile({
        full_name: profileName.trim(),
        phone: profilePhone.trim() || null,
      });
      await refreshSession();
      setActionMessage("Customer profile updated successfully.");
    } catch (err) {
      setDashboardError(formatServiceRequestApiError(err));
    } finally {
      setProfileSaving(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  const sidebarItems = CUSTOMER_TABS.map((tab) => {
    if (tab.key === "bookings" && summary?.active_bookings) {
      return { ...tab, badge: summary.active_bookings };
    }
    if (tab.key === "messages") {
      const unread = notifications.filter((n) => !n.is_read).length;
      return unread > 0 ? { ...tab, badge: unread } : tab;
    }
    return tab;
  });

  return (
    <div className="dashboard-shell">
      <Sidebar
        roleTitle="Customer"
        userName={user?.full_name || "Customer"}
        userSubtitle={user?.email || ""}
        items={sidebarItems}
        activeKey={activeTab}
        onSelect={setActiveTab}
        onLogout={handleLogout}
      />

      <section className="dashboard-main-panel">
        <PageHeader
          eyebrow="Customer Workspace"
          title={`Welcome, ${user?.full_name || "Customer"}`}
          subtitle="Manage service requests, review deterministic provider matches, track bookings, and submit verified reviews."
          action={
            <button
              type="button"
              className="btn-primary"
              onClick={() => setActiveTab("find-services")}
            >
              + New Service Request
            </button>
          }
        />

        {dashboardError && (
          <ErrorMessage
            title="Dashboard Notice"
            message={dashboardError}
            onRetry={loadDashboard}
          />
        )}

        {actionMessage && (
          <div className="persisted-banner" role="status">
            <span>{actionMessage}</span>
          </div>
        )}

        {isLoading && <LoadingSkeleton count={4} columnsClass="stats-grid" />}

        {!isLoading && activeTab === "overview" && (
          <>
            <div className="stats-grid">
              <StatCard label="Total Requests" value={summary?.total_requests ?? 0} />
              <StatCard label="Pending Requests" value={summary?.pending_requests ?? 0} />
              <StatCard label="Active Bookings" value={summary?.active_bookings ?? 0} />
              <StatCard label="Completed Services" value={summary?.completed_services ?? 0} />
            </div>

            <div>
              <div className="section-header-row">
                <h2 className="result-title">Popular Service Categories</h2>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => setActiveTab("find-services")}
                >
                  Request Custom Service
                </button>
              </div>
              {categories.length === 0 ? (
                <EmptyState
                  title="No Service Categories Available"
                  message="No active categories were returned by the catalog service."
                />
              ) : (
                <div className="categories-grid">
                  {categories.map((cat) => (
                    <ServiceCategoryCard key={cat.id || cat.canonical_key} category={cat} />
                  ))}
                </div>
              )}
            </div>
          </>
        )}

        {activeTab === "find-services" && (
          <ServiceRequestPage
            embedded
            persistedRequestId={persistedRequestId}
            onRequestPersisted={(id) => setPersistedRequestId(id)}
            onBookingCreated={() => {
              loadDashboard();
            }}
          />
        )}

        {activeTab === "helpers" && (
          <HelperHiringSection
            workflowType="customer_to_helper"
            onBookingCreated={() => {
              loadDashboard();
            }}
          />
        )}

        {!isLoading && activeTab === "requests" && (
          <div className="dashboard-records-list">
            {requests.length === 0 ? (
              <EmptyState
                title="No Service Requests Yet"
                message="Submit your first repair or maintenance issue under Find Services."
                action={
                  <button
                    type="button"
                    className="btn-primary"
                    onClick={() => setActiveTab("find-services")}
                  >
                    Create Service Request
                  </button>
                }
              />
            ) : (
              requests.map((req) => (
                <article key={req.id} className="record-row-card">
                  <div className="record-row-top">
                    <div>
                      <h3 className="category-card-title">
                        {req.selected_service_category || "Pending Classification"}
                      </h3>
                      <p className="provider-area">{req.request_text}</p>
                    </div>
                    <StatusBadge
                      tone={req.status === "booked" ? "success" : req.status === "open" ? "secondary" : "neutral"}
                    >
                      {req.status}
                    </StatusBadge>
                  </div>
                  <div className="record-row-meta">
                    <span>City: {req.address?.city}</span>
                    <span>Urgency: {req.urgency}</span>
                    <span>Duration: {req.expected_duration_hours} hrs</span>
                  </div>
                  {req.status === "open" && (
                    <div className="record-row-actions">
                      <button
                        type="button"
                        className="btn-primary"
                        onClick={() => handleOpenInlineDiscovery(req.id, inlineRadiusKm)}
                      >
                        Discover Nearby Providers
                      </button>
                    </div>
                  )}
                </article>
              ))
            )}

            {discoverReqId && (
              <ProviderDiscoverySection
                requestId={discoverReqId}
                discoveryResult={inlineProviders}
                isLoading={inlineLoading}
                error={inlineError}
                maxDistanceKm={inlineRadiusKm}
                onDistanceChange={(nextKm) => {
                  setInlineRadiusKm(nextKm);
                  handleOpenInlineDiscovery(discoverReqId, nextKm);
                }}
                onRetry={() => handleOpenInlineDiscovery(discoverReqId, inlineRadiusKm)}
                onSelectProvider={handleInlineSelectProvider}
                selectingProviderId={selectingWorkerId}
              />
            )}
          </div>
        )}

        {!isLoading && activeTab === "bookings" && (
          <div className="dashboard-records-list">
            {reviewBooking && (
              <form className="card form-card" onSubmit={handleSubmitReview}>
                <h3 className="result-title">
                  Submit Review for {reviewBooking.booking_code}
                </h3>
                <div className="grid-two">
                  <div className="field-group">
                    <label className="field-label required" htmlFor="revRating">
                      Rating (1 to 5)
                    </label>
                    <select
                      id="revRating"
                      className="input-control"
                      value={reviewRating}
                      onChange={(e) => setReviewRating(e.target.value)}
                    >
                      <option value="5">5 - Excellent</option>
                      <option value="4">4 - Good</option>
                      <option value="3">3 - Average</option>
                      <option value="2">2 - Fair</option>
                      <option value="1">1 - Poor</option>
                    </select>
                  </div>
                  <div className="field-group">
                    <label className="field-label" htmlFor="revComment">
                      Review Comment (Optional)
                    </label>
                    <input
                      id="revComment"
                      type="text"
                      className="input-control"
                      value={reviewComment}
                      onChange={(e) => setReviewComment(e.target.value)}
                    />
                  </div>
                </div>
                <div className="record-row-actions">
                  <button type="submit" className="btn-primary" disabled={isSubmittingReview}>
                    {isSubmittingReview ? "Submitting..." : "Submit Verified Review"}
                  </button>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => setReviewBooking(null)}
                  >
                    Cancel
                  </button>
                </div>
              </form>
            )}

            {bookings.length === 0 ? (
              <EmptyState
                title="No Bookings Yet"
                message="After creating an open service request, select an eligible provider to create a booking."
              />
            ) : (
              bookings.map((item) => (
                <BookingCard
                  key={item.booking.id}
                  item={item}
                  viewerRole="customer"
                  busyBookingId={busyBookingId}
                  onAction={handleBookingAction}
                  onOpenReview={(bk) => setReviewBooking(bk)}
                />
              ))
            )}
          </div>
        )}

        {!isLoading && activeTab === "messages" && (
          <div className="dashboard-records-list">
            <div className="category-hint-banner">
              <strong>Notifications &amp; Messaging Status:</strong> Persisted booking event
              notifications from MongoDB are shown below. Direct real-time participant chat
              requires Phase 12 Socket.IO endpoints and is kept transparent until implemented.
            </div>
            {notifications.length === 0 ? (
              <EmptyState
                title="No Notifications Yet"
                message="Booking acceptances, declines, and completion updates will appear here."
              />
            ) : (
              notifications.map((notif) => (
                <article key={notif.id} className="record-row-card">
                  <div className="record-row-top">
                    <div>
                      <h3 className="category-card-title">{notif.title}</h3>
                      <p className="provider-area">{notif.body}</p>
                    </div>
                    <StatusBadge tone={notif.is_read ? "neutral" : "secondary"}>
                      {notif.is_read ? "Read" : "Unread"}
                    </StatusBadge>
                  </div>
                  {!notif.is_read && (
                    <div className="record-row-actions">
                      <button
                        type="button"
                        className="btn-secondary"
                        onClick={async () => {
                          await markNotificationRead(notif.id);
                          loadDashboard();
                        }}
                      >
                        Mark as Read
                      </button>
                    </div>
                  )}
                </article>
              ))
            )}
          </div>
        )}

        {!isLoading && activeTab === "reviews" && (
          <div className="dashboard-records-list">
            {reviews.length === 0 ? (
              <EmptyState
                title="No Submitted Reviews Yet"
                message="Completed bookings appear under My Bookings with an option to leave a verified review."
              />
            ) : (
              reviews.map((rev) => (
                <article key={rev.id} className="record-row-card">
                  <div className="record-row-top">
                    <h3 className="category-card-title">Rating: {rev.rating} / 5</h3>
                    <StatusBadge tone="success">{rev.canonical_category_key}</StatusBadge>
                  </div>
                  {rev.comment && <p className="provider-bio">{rev.comment}</p>}
                </article>
              ))
            )}
          </div>
        )}

        {activeTab === "profile" && (
          <form className="card form-card" onSubmit={handleSaveProfile}>
            <h2 className="result-title">My Account Profile</h2>
            <div className="grid-two">
              <div className="field-group">
                <label className="field-label required" htmlFor="custProfName">
                  Full Name
                </label>
                <input
                  id="custProfName"
                  type="text"
                  className="input-control"
                  value={profileName}
                  onChange={(e) => setProfileName(e.target.value)}
                  required
                />
              </div>
              <div className="field-group">
                <label className="field-label" htmlFor="custProfPhone">
                  Phone Number (E.164 optional)
                </label>
                <input
                  id="custProfPhone"
                  type="tel"
                  className="input-control"
                  value={profilePhone}
                  onChange={(e) => setProfilePhone(e.target.value)}
                />
              </div>
            </div>
            <p className="helper-text">Account Email: {user?.email}</p>
            <div className="form-actions">
              <button type="submit" className="btn-primary" disabled={profileSaving}>
                {profileSaving ? "Saving..." : "Save Profile"}
              </button>
            </div>
          </form>
        )}
      </section>
    </div>
  );
}
