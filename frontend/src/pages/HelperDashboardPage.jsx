import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import BookingCard from "../components/BookingCard";
import EmptyState from "../components/EmptyState";
import ErrorMessage from "../components/ErrorMessage";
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
  applyToHelperRequirement,
  fetchHelperProfile,
  fetchHelperSummary,
  fetchMyHelperApplications,
  fetchNearbyHelperRequirements,
  transitionHelperApplication,
  updateHelperAvailability,
} from "../services/helperWorkflowApi";
import { formatServiceRequestApiError } from "../services/serviceRequestApi";

const HELPER_TABS = [
  { key: "overview", label: "Overview" },
  { key: "requirements", label: "Nearby Requirements" },
  { key: "applications", label: "My Applications" },
  { key: "assigned", label: "Assigned Work" },
  { key: "availability", label: "Availability" },
  { key: "skills", label: "My Skills" },
  { key: "messages", label: "Messages" },
];

export default function HelperDashboardPage() {
  const { user, helperProfile: authHelperProfile, logout, refreshSession } = useAuth();
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState("overview");
  const [summary, setSummary] = useState(null);
  const [profile, setProfile] = useState(authHelperProfile || null);
  const [nearbyRequirements, setNearbyRequirements] = useState([]);
  const [applications, setApplications] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [notifications, setNotifications] = useState([]);

  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busyId, setBusyId] = useState(null);

  const loadHelperWorkspace = useCallback(async () => {
    setIsLoading(true);
    setError("");
    try {
      const [sumData, profData, nearbyData, appData, bookData, notifData] = await Promise.all([
        fetchHelperSummary(),
        fetchHelperProfile(),
        fetchNearbyHelperRequirements(25),
        fetchMyHelperApplications(),
        fetchMyBookings(),
        fetchMyNotifications(),
      ]);
      setSummary(sumData);
      setProfile(profData);
      setNearbyRequirements(Array.isArray(nearbyData) ? nearbyData : []);
      setApplications(Array.isArray(appData) ? appData : []);
      setBookings(Array.isArray(bookData) ? bookData : []);
      setNotifications(Array.isArray(notifData) ? notifData : []);
    } catch (err) {
      setError(formatServiceRequestApiError(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadHelperWorkspace();
  }, [loadHelperWorkspace]);

  const handleToggleAvailability = async () => {
    const nextVal = !(summary?.is_available ?? profile?.is_available);
    setBusyId("availability");
    setError("");
    setNotice("");
    try {
      const updated = await updateHelperAvailability(nextVal);
      setProfile(updated);
      setNotice(`Helper availability updated to ${updated.is_available ? "Available" : "Unavailable"}.`);
      await loadHelperWorkspace();
      await refreshSession();
    } catch (err) {
      setError(formatServiceRequestApiError(err));
    } finally {
      setBusyId(null);
    }
  };

  const handleApply = async (requirementId) => {
    setBusyId(requirementId);
    setError("");
    setNotice("");
    try {
      await applyToHelperRequirement(requirementId, "Available and ready to assist on schedule.");
      setNotice("Application submitted cleanly with Model 3 suitability evaluation.");
      await loadHelperWorkspace();
      setActiveTab("applications");
    } catch (err) {
      setError(formatServiceRequestApiError(err));
    } finally {
      setBusyId(null);
    }
  };

  const handleApplicationTransition = async (applicationId, status) => {
    setBusyId(applicationId);
    setError("");
    setNotice("");
    try {
      const updated = await transitionHelperApplication(applicationId, status);
      setNotice(
        updated.booking_id
          ? "Invitation accepted and assignment added to Assigned Work."
          : `Application updated to ${updated.status}.`
      );
      await loadHelperWorkspace();
    } catch (err) {
      setError(formatServiceRequestApiError(err));
    } finally {
      setBusyId(null);
    }
  };

  const handleBookingAction = async (bookingId, action) => {
    setBusyId(bookingId);
    setError("");
    setNotice("");
    try {
      const updated = await performBookingAction(bookingId, action);
      setNotice(`Assignment ${updated.booking_code} updated cleanly to ${updated.status}.`);
      await loadHelperWorkspace();
    } catch (err) {
      setError(formatServiceRequestApiError(err));
    } finally {
      setBusyId(null);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  const sidebarItems = HELPER_TABS.map((tab) => {
    if (tab.key === "requirements" && nearbyRequirements.length > 0) {
      return { ...tab, badge: nearbyRequirements.length };
    }
    if (tab.key === "assigned" && summary?.active_assignments_count) {
      return { ...tab, badge: summary.active_assignments_count };
    }
    if (tab.key === "messages") {
      const unread = notifications.filter((n) => !n.is_read).length;
      return unread > 0 ? { ...tab, badge: unread } : tab;
    }
    return tab;
  });

  const appliedRequirementIds = new Set(applications.map((item) => item.application.requirement_id));

  return (
    <div className="dashboard-shell">
      <Sidebar
        roleTitle="Helper"
        userName={user?.full_name || "Helper"}
        userSubtitle={user?.email || ""}
        items={sidebarItems}
        activeKey={activeTab}
        onSelect={setActiveTab}
        onLogout={handleLogout}
      />

      <section className="dashboard-main-panel">
        <PageHeader
          eyebrow="Helper Workspace"
          title={`Welcome, ${user?.full_name || "Helper"}`}
          subtitle="Browse nearby customer and provider support opportunities, respond to invitations, manage active assignments, and track workload."
          action={
            profile && (
              <StatusBadge tone={profile.verification_status === "verified" ? "success" : "warning"}>
                {profile.verification_status === "verified"
                  ? "Verified Helper"
                  : `Verification: ${profile.verification_status}`}
              </StatusBadge>
            )
          }
        />

        {error && <ErrorMessage title="Helper Notice" message={error} onRetry={loadHelperWorkspace} />}
        {notice && (
          <div className="persisted-banner" role="status">
            <span>{notice}</span>
          </div>
        )}

        {isLoading && <LoadingSkeleton count={4} columnsClass="stats-grid" />}

        {!isLoading && activeTab === "overview" && summary && (
          <>
            <div className="stats-grid">
              <StatCard label="Nearby Opportunities" value={summary.nearby_open_opportunities} />
              <StatCard label="Open Applications" value={summary.pending_applications_or_invites} />
              <StatCard label="Active Assignments" value={summary.active_assignments_count} />
              <StatCard
                label="Workload Capacity"
                value={`${summary.current_workload} / ${summary.max_active_workload}`}
                hint={`${summary.remaining_capacity} open slots`}
              />
            </div>

            <div className="card record-row-card">
              <div className="record-row-top">
                <div>
                  <h2 className="result-title">Helper Readiness &amp; Availability</h2>
                  <p className="provider-area">
                    Completed Jobs: <strong>{summary.completed_assignments_count}</strong> · Rating:{" "}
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
                  disabled={busyId === "availability"}
                  onClick={handleToggleAvailability}
                >
                  {summary.is_available ? "Pause Availability" : "Go Available"}
                </button>
              </div>
            </div>
          </>
        )}

        {!isLoading && activeTab === "requirements" && (
          <div className="dashboard-records-list">
            {nearbyRequirements.length === 0 ? (
              <EmptyState
                title="No Nearby Open Helper Requirements"
                message="Open customer-to-helper and provider-to-helper tasks matching your registered skills inside 25 km appear here."
              />
            ) : (
              nearbyRequirements.map((req) => {
                const alreadyApplied = appliedRequirementIds.has(req.id);
                return (
                  <article key={req.id} className="record-row-card">
                    <div className="record-row-top">
                      <div>
                        <p className="eyebrow">{req.workflow_type.replace(/_/g, " ")}</p>
                        <h3 className="category-card-title">{req.title}</h3>
                        <p className="provider-area">
                          {req.required_skill_label} · {req.locality ? `${req.locality}, ` : ""}
                          {req.city} ({req.distance_km.toFixed(1)} km away)
                        </p>
                      </div>
                      <StatusBadge tone="secondary">
                        {req.filled_workers_count} / {req.number_of_workers} filled
                      </StatusBadge>
                    </div>
                    <p className="provider-bio">{req.description}</p>
                    <div className="record-row-meta">
                      <span>Complexity: {req.task_complexity}</span>
                      <span>Duration: {req.expected_duration_hours} hrs</span>
                      <span>Urgency: {req.urgency}</span>
                    </div>
                    <div className="record-row-actions">
                      {alreadyApplied ? (
                        <StatusBadge tone="success">Already Applied / Invited</StatusBadge>
                      ) : (
                        <button
                          type="button"
                          className="btn-primary"
                          disabled={busyId === req.id}
                          onClick={() => handleApply(req.id)}
                        >
                          {busyId === req.id ? "Applying..." : "Apply to Requirement"}
                        </button>
                      )}
                    </div>
                  </article>
                );
              })
            )}
          </div>
        )}

        {!isLoading && activeTab === "applications" && (
          <div className="dashboard-records-list">
            {applications.length === 0 ? (
              <EmptyState
                title="No Helper Applications Yet"
                message="Apply to a nearby requirement or respond to invitations sent by customers and providers."
              />
            ) : (
              applications.map((item) => {
                const app = item.application;
                return (
                  <article key={app.id} className="record-row-card">
                    <div className="record-row-top">
                      <div>
                        <p className="eyebrow">{app.initiator_type.replace(/_/g, " ")}</p>
                        <h3 className="category-card-title">
                          {item.requirement_title || app.requirement_id}
                        </h3>
                        <p className="provider-area">
                          {item.required_skill_label} · Requester: {item.requester_name} ·{" "}
                          {item.locality ? `${item.locality}, ` : ""}
                          {item.city}
                        </p>
                      </div>
                      <StatusBadge
                        tone={
                          app.status === "accepted"
                            ? "success"
                            : app.status === "rejected"
                              ? "error"
                              : "warning"
                        }
                      >
                        {app.status}
                      </StatusBadge>
                    </div>
                    <div className="record-row-actions">
                      {app.status === "invited" && (
                        <>
                          <button
                            type="button"
                            className="btn-primary"
                            disabled={busyId === app.id}
                            onClick={() => handleApplicationTransition(app.id, "accepted")}
                          >
                            Accept Invitation
                          </button>
                          <button
                            type="button"
                            className="btn-secondary"
                            disabled={busyId === app.id}
                            onClick={() => handleApplicationTransition(app.id, "rejected")}
                          >
                            Decline
                          </button>
                        </>
                      )}
                      {["pending", "shortlisted"].includes(app.status) && (
                        <button
                          type="button"
                          className="btn-secondary"
                          disabled={busyId === app.id}
                          onClick={() => handleApplicationTransition(app.id, "withdrawn")}
                        >
                          Withdraw Application
                        </button>
                      )}
                    </div>
                  </article>
                );
              })
            )}
          </div>
        )}

        {!isLoading && activeTab === "assigned" && (
          <div className="dashboard-records-list">
            {bookings.length === 0 ? (
              <EmptyState
                title="No Assigned Helper Work Yet"
                message="Confirmed customer-to-helper and provider-to-helper jobs appear here with unlocked street details."
              />
            ) : (
              bookings.map((item) => (
                <BookingCard
                  key={item.booking.id}
                  item={item}
                  viewerRole="provider"
                  busyBookingId={busyId}
                  onAction={handleBookingAction}
                />
              ))
            )}
          </div>
        )}

        {!isLoading && (activeTab === "skills" || activeTab === "availability") && profile && (
          <div className="card record-row-card">
            <h2 className="result-title">Helper Skill Profile &amp; Availability</h2>
            <div className="record-row-meta">
              <span>Experience: {profile.experience_years} yrs</span>
              <span>
                Area: {profile.locality ? `${profile.locality}, ` : ""}
                {profile.city} ({profile.location_zone})
              </span>
              <span>Service Radius: {profile.service_radius_km} km</span>
              <span>Availability: {profile.is_available ? "Available" : "Unavailable"}</span>
              <span>
                Workload: {profile.current_workload} / {profile.max_active_workload}
              </span>
            </div>
            <div className="skills-list">
              {profile.skills.map((skill) => (
                <span key={skill} className="skill-chip">
                  {skill}
                </span>
              ))}
            </div>
            <div className="record-row-actions">
              <button
                type="button"
                className={profile.is_available ? "btn-secondary" : "btn-primary"}
                disabled={busyId === "availability"}
                onClick={handleToggleAvailability}
              >
                {profile.is_available ? "Set Unavailable" : "Go Available"}
              </button>
            </div>
          </div>
        )}

        {!isLoading && activeTab === "messages" && (
          <div className="dashboard-records-list">
            {notifications.length === 0 ? (
              <EmptyState
                title="No Notifications Yet"
                message="Helper invitations, assignment confirmations, and verification updates appear here."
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
                          loadHelperWorkspace();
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
