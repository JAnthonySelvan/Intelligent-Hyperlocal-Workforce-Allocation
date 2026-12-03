import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import EmptyState from "../components/EmptyState";
import ErrorMessage from "../components/ErrorMessage";
import LoadingSkeleton from "../components/LoadingSkeleton";
import PageHeader from "../components/PageHeader";
import ServiceCategoryCard from "../components/ServiceCategoryCard";
import Sidebar from "../components/Sidebar";
import StatCard from "../components/StatCard";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import {
  fetchAdminOverview,
  fetchAdminUsers,
  fetchAdminWorkers,
  updateAdminUserStatus,
  verifyWorkerProfile,
} from "../services/adminApi";
import { fetchServiceCategories } from "../services/serviceCategoryApi";
import { formatServiceRequestApiError } from "../services/serviceRequestApi";

const ADMIN_TABS = [
  { key: "overview", label: "Overview" },
  { key: "workers", label: "Verify Workers" },
  { key: "users", label: "Users Moderation" },
  { key: "categories", label: "Service Categories" },
];

export default function AdminDashboardPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState("overview");
  const [overview, setOverview] = useState(null);
  const [workers, setWorkers] = useState([]);
  const [usersList, setUsersList] = useState([]);
  const [categories, setCategories] = useState([]);

  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busyId, setBusyId] = useState(null);

  const loadAdminConsole = useCallback(async () => {
    setIsLoading(true);
    setError("");
    try {
      const [ovData, workerData, userData, catData] = await Promise.all([
        fetchAdminOverview(),
        fetchAdminWorkers(),
        fetchAdminUsers(),
        fetchServiceCategories(),
      ]);
      setOverview(ovData);
      setWorkers(Array.isArray(workerData) ? workerData : []);
      setUsersList(Array.isArray(userData) ? userData : []);
      setCategories(Array.isArray(catData?.categories) ? catData.categories : []);
    } catch (err) {
      setError(formatServiceRequestApiError(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAdminConsole();
  }, [loadAdminConsole]);

  const handleVerifyWorker = async (worker, verificationStatus) => {
    setBusyId(worker.profile_id);
    setError("");
    setNotice("");
    try {
      const updated = await verifyWorkerProfile(
        worker.worker_role,
        worker.profile_id,
        verificationStatus,
        `Updated to ${verificationStatus} by Admin Console`
      );
      setNotice(
        `${updated.full_name} (${updated.worker_role}) verification updated to ${updated.verification_status}.`
      );
      await loadAdminConsole();
    } catch (err) {
      setError(formatServiceRequestApiError(err));
    } finally {
      setBusyId(null);
    }
  };

  const handleToggleUserStatus = async (targetUser, nextStatus) => {
    setBusyId(targetUser.id);
    setError("");
    setNotice("");
    try {
      const updated = await updateAdminUserStatus(targetUser.id, nextStatus);
      setNotice(`Account for ${updated.email} is now ${updated.account_status}.`);
      await loadAdminConsole();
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

  const pendingWorkersCount =
    (overview?.pending_provider_verifications || 0) + (overview?.pending_helper_verifications || 0);

  const sidebarItems = ADMIN_TABS.map((tab) =>
    tab.key === "workers" && pendingWorkersCount > 0
      ? { ...tab, badge: pendingWorkersCount }
      : tab
  );

  return (
    <div className="dashboard-shell">
      <Sidebar
        roleTitle="Admin"
        userName={user?.full_name || "Admin"}
        userSubtitle={user?.email || ""}
        items={sidebarItems}
        activeKey={activeTab}
        onSelect={setActiveTab}
        onLogout={handleLogout}
      />

      <section className="dashboard-main-panel">
        <PageHeader
          eyebrow="Platform Governance"
          title="Platform Admin Console"
          subtitle="Live MongoDB platform metrics, provider and helper verification approvals, and account moderation."
          action={<StatusBadge tone="primary">Role: admin</StatusBadge>}
        />

        {error && <ErrorMessage title="Admin Error" message={error} onRetry={loadAdminConsole} />}
        {notice && (
          <div className="persisted-banner" role="status">
            <span>{notice}</span>
          </div>
        )}

        {isLoading && <LoadingSkeleton count={4} columnsClass="stats-grid" />}

        {!isLoading && activeTab === "overview" && overview && (
          <>
            <div className="stats-grid">
              <StatCard
                label="Total Platform Users"
                value={overview.total_users}
                hint={`${overview.total_customers} customers · ${overview.total_providers} providers · ${overview.total_helpers} helpers`}
              />
              <StatCard
                label="Pending Verifications"
                value={
                  overview.pending_provider_verifications + overview.pending_helper_verifications
                }
                hint={`${overview.verified_providers} verified providers · ${overview.verified_helpers} verified helpers`}
              />
              <StatCard
                label="Active & Completed Bookings"
                value={overview.total_bookings}
                hint={`${overview.active_bookings} active · ${overview.completed_bookings} completed`}
              />
              <StatCard
                label="Open Requests & Reviews"
                value={`${overview.open_service_requests} req · ${overview.open_helper_requirements} c2h/p2h`}
                hint={`${overview.visible_reviews_count} verified reviews`}
              />
            </div>

            <div className="card record-row-card">
              <h2 className="result-title">Admin Operational Summary</h2>
              <p className="provider-area">
                All counters above come directly from MongoDB Atlas collection queries. Use Verify
                Workers to approve newly onboarded Providers and Helpers so they become eligible for
                customer matching.
              </p>
            </div>
          </>
        )}

        {!isLoading && activeTab === "workers" && (
          <div className="dashboard-records-list">
            {workers.length === 0 ? (
              <EmptyState
                title="No Worker Profiles Registered"
                message="Service provider and helper profiles awaiting or completed verification appear here."
              />
            ) : (
              workers.map((worker) => (
                <article key={worker.profile_id} className="record-row-card">
                  <div className="record-row-top">
                    <div>
                      <p className="eyebrow">{worker.worker_role}</p>
                      <h3 className="category-card-title">{worker.full_name}</h3>
                      <p className="provider-area">
                        {worker.email} · {worker.locality ? `${worker.locality}, ` : ""}
                        {worker.city}
                      </p>
                    </div>
                    <StatusBadge
                      tone={
                        worker.verification_status === "verified"
                          ? "success"
                          : worker.verification_status === "rejected"
                            ? "error"
                            : "warning"
                      }
                    >
                      {worker.verification_status}
                    </StatusBadge>
                  </div>
                  <div className="record-row-meta">
                    <span>Experience: {worker.experience_years} yrs</span>
                    <span>
                      Workload: {worker.current_workload} / {worker.max_active_workload}
                    </span>
                    <span>Completed: {worker.completed_jobs_count}</span>
                  </div>
                  <div className="skills-list">
                    {worker.primary_category_or_skills.map((item) => (
                      <span key={item} className="skill-chip">
                        {item}
                      </span>
                    ))}
                  </div>
                  <div className="record-row-actions">
                    {worker.verification_status !== "verified" && (
                      <button
                        type="button"
                        className="btn-primary"
                        disabled={busyId === worker.profile_id}
                        onClick={() => handleVerifyWorker(worker, "verified")}
                      >
                        Approve Verification
                      </button>
                    )}
                    {worker.verification_status !== "rejected" && (
                      <button
                        type="button"
                        className="btn-secondary"
                        disabled={busyId === worker.profile_id}
                        onClick={() => handleVerifyWorker(worker, "rejected")}
                      >
                        Reject
                      </button>
                    )}
                  </div>
                </article>
              ))
            )}
          </div>
        )}

        {!isLoading && activeTab === "users" && (
          <div className="dashboard-records-list">
            {usersList.map((u) => (
              <article key={u.id} className="record-row-card">
                <div className="record-row-top">
                  <div>
                    <h3 className="category-card-title">{u.full_name}</h3>
                    <p className="provider-area">
                      {u.email} · Role: {u.role}
                    </p>
                  </div>
                  <StatusBadge tone={u.account_status === "active" ? "success" : "error"}>
                    {u.account_status}
                  </StatusBadge>
                </div>
                {u.role !== "admin" && (
                  <div className="record-row-actions">
                    {u.account_status === "active" ? (
                      <button
                        type="button"
                        className="btn-secondary"
                        disabled={busyId === u.id}
                        onClick={() => handleToggleUserStatus(u, "suspended")}
                      >
                        Suspend Account
                      </button>
                    ) : (
                      <button
                        type="button"
                        className="btn-primary"
                        disabled={busyId === u.id}
                        onClick={() => handleToggleUserStatus(u, "active")}
                      >
                        Activate Account
                      </button>
                    )}
                  </div>
                )}
              </article>
            ))}
          </div>
        )}

        {!isLoading && activeTab === "categories" && (
          <div className="categories-grid">
            {categories.map((cat) => (
              <ServiceCategoryCard key={cat.id || cat.canonical_key} category={cat} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
