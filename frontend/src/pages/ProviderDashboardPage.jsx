import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import BookingCard from "../components/BookingCard";
import EmptyState from "../components/EmptyState";
import ErrorMessage from "../components/ErrorMessage";
import HelperHiringSection from "../components/HelperHiringSection";
import LoadingSkeleton from "../components/LoadingSkeleton";
import PageHeader from "../components/PageHeader";
import Sidebar from "../components/Sidebar";
import StatCard from "../components/StatCard";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import {
  fetchMyBookings,
  fetchMyNotifications,
  markNotificationRead,
  performBookingAction,
} from "../services/bookingApi";
import {
  fetchProviderProfile,
  fetchProviderSummary,
  updateProviderAvailability,
  updateProviderProfile,
} from "../services/dashboardApi";
import { fetchServiceCategories } from "../services/serviceCategoryApi";
import { formatServiceRequestApiError } from "../services/serviceRequestApi";

const PROVIDER_TABS = [
  { key: "overview", label: "Overview" },
  { key: "incoming", label: "Incoming Requests" },
  { key: "active", label: "Active Jobs" },
  { key: "completed", label: "Completed Jobs" },
  { key: "helpers", label: "Hire Helpers" },
  { key: "availability", label: "Availability" },
  { key: "services", label: "My Services" },
  { key: "profile", label: "My Profile" },
  { key: "messages", label: "Messages" },
];

export default function ProviderDashboardPage() {
  const { user, logout, refreshSession } = useAuth();
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState("overview");
  const [summary, setSummary] = useState(null);
  const [profile, setProfile] = useState(null);
  const [bookings, setBookings] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [catalogCategories, setCatalogCategories] = useState([]);

  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busyBookingId, setBusyBookingId] = useState(null);
  const [togglingAvailability, setTogglingAvailability] = useState(false);

  // Edit Services form
  const [primaryCategory, setPrimaryCategory] = useState("");
  const [skillsInput, setSkillsInput] = useState("");
  const [bioInput, setBioInput] = useState("");
  const [radiusInput, setRadiusInput] = useState("15");
  const [maxWorkloadInput, setMaxWorkloadInput] = useState("3");
  const [savingProfile, setSavingProfile] = useState(false);

  const loadProviderData = useCallback(async () => {
    setIsLoading(true);
    setError("");
    try {
      const [sumData, profData, bookData, notifData, catData] = await Promise.all([
        fetchProviderSummary(),
        fetchProviderProfile(),
        fetchMyBookings(),
        fetchMyNotifications(),
        fetchServiceCategories({ workerType: "service_provider" }),
      ]);
      setSummary(sumData);
      setProfile(profData);
      setBookings(Array.isArray(bookData) ? bookData : []);
      setNotifications(Array.isArray(notifData) ? notifData : []);
      setCatalogCategories(Array.isArray(catData?.categories) ? catData.categories : []);

      setPrimaryCategory(profData?.primary_category_key || "");
      setSkillsInput(Array.isArray(profData?.skills) ? profData.skills.join(", ") : "");
      setBioInput(profData?.bio || "");
      setRadiusInput(String(profData?.service_radius_km ?? 15));
      setMaxWorkloadInput(String(profData?.max_active_workload ?? 3));
    } catch (err) {
      setError(formatServiceRequestApiError(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadProviderData();
  }, [loadProviderData]);

  const handleBookingAction = async (bookingId, action) => {
    setBusyBookingId(bookingId);
    setError("");
    setNotice("");
    try {
      const updated = await performBookingAction(bookingId, action);
      setNotice(`Booking ${updated.booking_code} updated cleanly to ${updated.status}.`);
      await loadProviderData();
    } catch (err) {
      setError(formatServiceRequestApiError(err));
    } finally {
      setBusyBookingId(null);
    }
  };

  const handleToggleAvailability = async () => {
    if (!profile) return;
    setTogglingAvailability(true);
    setError("");
    setNotice("");
    try {
      const updated = await updateProviderAvailability(!profile.is_available);
      setProfile(updated);
      setNotice(
        updated.is_available
          ? "Availability enabled: eligible customers can discover and book you."
          : "Availability paused: you will not appear in open discovery searches."
      );
      await loadProviderData();
    } catch (err) {
      setError(formatServiceRequestApiError(err));
    } finally {
      setTogglingAvailability(false);
    }
  };

  const handleSaveServices = async (event) => {
    event.preventDefault();
    const parsedSkills = skillsInput
      .split(",")
      .map((s) => s.trim())
      .filter((s) => s.length >= 2);
    if (!primaryCategory || parsedSkills.length === 0) {
      setError("Primary category and at least one skill (2+ characters) are required.");
      return;
    }

    setSavingProfile(true);
    setError("");
    setNotice("");
    try {
      await updateProviderProfile({
        primary_category_key: primaryCategory,
        category_keys: Array.from(
          new Set([primaryCategory, ...(profile?.category_keys || [])])
        ).filter((k) => k === primaryCategory || profile?.category_keys?.includes(k)),
        skills: parsedSkills,
        bio: bioInput.trim() || null,
        service_radius_km: Number(radiusInput),
        max_active_workload: Number(maxWorkloadInput),
      });
      await refreshSession();
      await loadProviderData();
      setNotice("Service provider profile updated successfully.");
    } catch (err) {
      setError(formatServiceRequestApiError(err));
    } finally {
      setSavingProfile(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  const incomingBookings = bookings.filter((item) => item.booking.status === "pending_acceptance");
  const activeBookings = bookings.filter((item) =>
    ["accepted", "in_progress"].includes(item.booking.status)
  );
  const completedBookings = bookings.filter((item) => item.booking.status === "completed");

  const sidebarItems = PROVIDER_TABS.map((tab) => {
    if (tab.key === "incoming" && incomingBookings.length > 0) {
      return { ...tab, badge: incomingBookings.length };
    }
    if (tab.key === "active" && activeBookings.length > 0) {
      return { ...tab, badge: activeBookings.length };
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
        roleTitle="Service Provider"
        userName={user?.full_name || "Provider"}
        userSubtitle={user?.email || ""}
        items={sidebarItems}
        activeKey={activeTab}
        onSelect={setActiveTab}
        onLogout={handleLogout}
      />

      <section className="dashboard-main-panel">
        <PageHeader
          eyebrow="Provider Workspace"
          title={`Welcome, ${user?.full_name || "Provider"}`}
          subtitle="Respond to incoming customer bookings, manage active job progress, update availability, and monitor workload capacity."
          action={
            profile && (
              <StatusBadge tone={profile.verification_status === "verified" ? "success" : "warning"}>
                {profile.verification_status === "verified"
                  ? "Verified Provider"
                  : `Verification: ${profile.verification_status}`}
              </StatusBadge>
            )
          }
        />

        {error && <ErrorMessage title="Provider Error" message={error} onRetry={loadProviderData} />}
        {notice && (
          <div className="persisted-banner" role="status">
            <span>{notice}</span>
          </div>
        )}

        {isLoading && <LoadingSkeleton count={4} columnsClass="stats-grid" />}

        {!isLoading && activeTab === "overview" && summary && (
          <>
            <div className="stats-grid">
              <StatCard label="Incoming Requests" value={summary.incoming_requests_count} />
              <StatCard label="Active Jobs" value={summary.active_jobs_count} />
              <StatCard label="Completed Jobs" value={summary.completed_jobs_count} />
              <StatCard
                label="Workload Capacity"
                value={`${summary.current_workload} / ${summary.max_active_workload}`}
                hint={`${summary.remaining_capacity} open slots`}
              />
            </div>

            <div className="card record-row-card">
              <div className="record-row-top">
                <div>
                  <h2 className="result-title">Current Availability &amp; Rating</h2>
                  <p className="provider-area">
                    Rating:{" "}
                    <strong>
                      {summary.rating_average !== null && summary.rating_count > 0
                        ? `${summary.rating_average.toFixed(1)} / 5 (${summary.rating_count} reviews)`
                        : "No ratings yet"}
                    </strong>
                  </p>
                </div>
                <button
                  type="button"
                  className={summary.is_available ? "btn-secondary" : "btn-primary"}
                  disabled={togglingAvailability}
                  onClick={handleToggleAvailability}
                >
                  {summary.is_available ? "Pause Availability" : "Go Available"}
                </button>
              </div>
            </div>
          </>
        )}

        {!isLoading && activeTab === "incoming" && (
          <div className="dashboard-records-list">
            {incomingBookings.length === 0 ? (
              <EmptyState
                title="No Incoming Requests"
                message="Customer bookings waiting for your acceptance or decline will appear here."
              />
            ) : (
              incomingBookings.map((item) => (
                <BookingCard
                  key={item.booking.id}
                  item={item}
                  viewerRole={item.booking.requester_id === user?.id ? "customer" : "provider"}
                  busyBookingId={busyBookingId}
                  onAction={handleBookingAction}
                />
              ))
            )}
          </div>
        )}

        {!isLoading && activeTab === "active" && (
          <div className="dashboard-records-list">
            {activeBookings.length === 0 ? (
              <EmptyState
                title="No Active Jobs"
                message="Accepted jobs appear here so you can start work and mark completion."
              />
            ) : (
              activeBookings.map((item) => (
                <BookingCard
                  key={item.booking.id}
                  item={item}
                  viewerRole={item.booking.requester_id === user?.id ? "customer" : "provider"}
                  busyBookingId={busyBookingId}
                  onAction={handleBookingAction}
                />
              ))
            )}
          </div>
        )}

        {!isLoading && activeTab === "completed" && (
          <div className="dashboard-records-list">
            {completedBookings.length === 0 ? (
              <EmptyState
                title="No Completed Jobs Yet"
                message="Completed service bookings appear here once finished."
              />
            ) : (
              completedBookings.map((item) => (
                <BookingCard
                  key={item.booking.id}
                  item={item}
                  viewerRole={item.booking.requester_id === user?.id ? "customer" : "provider"}
                />
              ))
            )}
          </div>
        )}

        {activeTab === "helpers" && (
          <HelperHiringSection
            workflowType="provider_to_helper"
            onBookingCreated={() => {
              loadProviderData();
            }}
          />
        )}

        {!isLoading && activeTab === "availability" && profile && (
          <div className="card form-card">
            <h2 className="result-title">Availability &amp; Workload</h2>
            <p className="provider-area">
              Current Status:{" "}
              <strong>{profile.is_available ? "Available for new matches" : "Unavailable"}</strong> ·
              Active Workload:{" "}
              <strong>
                {profile.current_workload} / {profile.max_active_workload}
              </strong>
            </p>
            <div className="record-row-actions">
              <button
                type="button"
                className="btn-primary"
                disabled={togglingAvailability}
                onClick={handleToggleAvailability}
              >
                {togglingAvailability
                  ? "Updating..."
                  : profile.is_available
                    ? "Mark Unavailable"
                    : "Mark Available"}
              </button>
            </div>
          </div>
        )}

        {!isLoading && activeTab === "services" && profile && (
          <form className="card form-card" onSubmit={handleSaveServices}>
            <h2 className="result-title">My Services &amp; Coverage</h2>
            <div className="grid-two">
              <div className="field-group">
                <label className="field-label required" htmlFor="provPrimaryCat">
                  Primary Category
                </label>
                <select
                  id="provPrimaryCat"
                  className="input-control"
                  value={primaryCategory}
                  onChange={(e) => setPrimaryCategory(e.target.value)}
                >
                  {catalogCategories.map((cat) => (
                    <option key={cat.canonical_key} value={cat.canonical_key}>
                      {cat.display_name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field-group">
                <label className="field-label required" htmlFor="provSkillsEdit">
                  Skills (comma-separated)
                </label>
                <input
                  id="provSkillsEdit"
                  type="text"
                  className="input-control"
                  value={skillsInput}
                  onChange={(e) => setSkillsInput(e.target.value)}
                  required
                />
              </div>
              <div className="field-group">
                <label className="field-label required" htmlFor="provRadiusEdit">
                  Service Radius (km)
                </label>
                <input
                  id="provRadiusEdit"
                  type="number"
                  min="1"
                  max="100"
                  className="input-control"
                  value={radiusInput}
                  onChange={(e) => setRadiusInput(e.target.value)}
                />
              </div>
              <div className="field-group">
                <label className="field-label required" htmlFor="provCapEdit">
                  Max Concurrent Workload
                </label>
                <input
                  id="provCapEdit"
                  type="number"
                  min="1"
                  max="50"
                  className="input-control"
                  value={maxWorkloadInput}
                  onChange={(e) => setMaxWorkloadInput(e.target.value)}
                />
              </div>
            </div>
            <div className="field-group">
              <label className="field-label" htmlFor="provBioEdit">
                Bio
              </label>
              <textarea
                id="provBioEdit"
                rows={3}
                className="input-control"
                value={bioInput}
                onChange={(e) => setBioInput(e.target.value)}
              />
            </div>
            <div className="form-actions">
              <button type="submit" className="btn-primary" disabled={savingProfile}>
                {savingProfile ? "Saving..." : "Update Service Profile"}
              </button>
            </div>
          </form>
        )}

        {!isLoading && activeTab === "profile" && profile && (
          <div className="card record-row-card">
            <h2 className="result-title">Provider Profile Summary</h2>
            <div className="record-row-meta">
              <span>Name: {user?.full_name}</span>
              <span>Primary Category: {profile.primary_category_key}</span>
              <span>Categories: {profile.category_keys.join(", ")}</span>
              <span>Experience: {profile.experience_years} yrs</span>
              <span>
                Area: {profile.locality ? `${profile.locality}, ` : ""}
                {profile.city} ({profile.location_zone})
              </span>
              <span>Radius: {profile.service_radius_km} km</span>
              <span>Verification: {profile.verification_status}</span>
            </div>
            {profile.bio && <p className="provider-bio">{profile.bio}</p>}
            <div className="skills-list">
              {profile.skills.map((skill) => (
                <span key={skill} className="skill-chip">
                  {skill}
                </span>
              ))}
            </div>
          </div>
        )}

        {!isLoading && activeTab === "messages" && (
          <div className="dashboard-records-list">
            <div className="category-hint-banner">
              <strong>Notifications &amp; Messaging Status:</strong> Persisted booking alerts
              from MongoDB appear below. Live chat conversations are scheduled next.
            </div>
            {notifications.length === 0 ? (
              <EmptyState
                title="No Notifications Yet"
                message="New customer booking requests and cancellations will appear here."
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
                          loadProviderData();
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
      </section>
    </div>
  );
}
