import apiClient from "./apiClient";

export async function fetchAdminOverview() {
  const response = await apiClient.get("/api/v1/admin/overview");
  return response.data;
}

export async function fetchAdminWorkers(filters = {}) {
  const params = {};
  if (filters.workerRole) params.worker_role = filters.workerRole;
  if (filters.verificationStatus) params.verification_status = filters.verificationStatus;
  const response = await apiClient.get("/api/v1/admin/workers", { params });
  return response.data;
}

export async function verifyWorkerProfile(workerRole, profileId, verificationStatus, reason = "") {
  const resource = workerRole === "helper" ? "helpers" : "providers";
  const response = await apiClient.patch(
    `/api/v1/admin/${resource}/${encodeURIComponent(profileId)}/verify`,
    {
      verification_status: verificationStatus,
      reason: reason && reason.trim() ? reason.trim() : null,
    }
  );
  return response.data;
}

export async function fetchAdminUsers(role = "") {
  const params = role ? { role } : {};
  const response = await apiClient.get("/api/v1/admin/users", { params });
  return response.data;
}

export async function updateAdminUserStatus(userId, accountStatus) {
  const response = await apiClient.patch(
    `/api/v1/admin/users/${encodeURIComponent(userId)}/status`,
    { account_status: accountStatus }
  );
  return response.data;
}
