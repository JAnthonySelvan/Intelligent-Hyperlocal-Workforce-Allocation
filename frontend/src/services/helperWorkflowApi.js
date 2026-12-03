import apiClient from "./apiClient";

export async function fetchHelperSummary() {
  const response = await apiClient.get("/api/v1/helpers/me/summary");
  return response.data;
}

export async function fetchHelperProfile() {
  const response = await apiClient.get("/api/v1/helpers/me/profile");
  return response.data;
}

export async function updateHelperAvailability(isAvailable) {
  const response = await apiClient.patch("/api/v1/helpers/me/availability", {
    is_available: Boolean(isAvailable),
  });
  return response.data;
}

export async function fetchNearbyHelperRequirements(maxDistanceKm = 25) {
  const response = await apiClient.get("/api/v1/helper-requirements/nearby", {
    params: { max_distance_km: maxDistanceKm },
  });
  return response.data;
}

export async function fetchMyHelperRequirements() {
  const response = await apiClient.get("/api/v1/helper-requirements/mine");
  return response.data;
}

export async function createHelperRequirement(payload) {
  const response = await apiClient.post("/api/v1/helper-requirements", payload);
  return response.data;
}

export async function evaluateHelpersWithModel3(requirementId, maxDistanceKm = 25) {
  const response = await apiClient.post(
    `/api/v1/helper-requirements/${encodeURIComponent(requirementId)}/evaluate-helpers`,
    null,
    { params: { max_distance_km: maxDistanceKm } }
  );
  return response.data;
}

export async function applyToHelperRequirement(requirementId, coverNote = "") {
  const response = await apiClient.post(
    `/api/v1/helper-requirements/${encodeURIComponent(requirementId)}/apply`,
    { cover_note: coverNote && coverNote.trim() ? coverNote.trim() : null }
  );
  return response.data;
}

export async function inviteHelperToRequirement(requirementId, helperId, coverNote = "") {
  const response = await apiClient.post(
    `/api/v1/helper-requirements/${encodeURIComponent(requirementId)}/invite`,
    {
      helper_id: helperId,
      cover_note: coverNote && coverNote.trim() ? coverNote.trim() : null,
    }
  );
  return response.data;
}

export async function fetchRequirementApplications(requirementId) {
  const response = await apiClient.get(
    `/api/v1/helper-requirements/${encodeURIComponent(requirementId)}/applications`
  );
  return response.data;
}

export async function fetchMyHelperApplications() {
  const response = await apiClient.get("/api/v1/helper-applications/mine");
  return response.data;
}

export async function transitionHelperApplication(applicationId, status) {
  const response = await apiClient.patch(
    `/api/v1/helper-applications/${encodeURIComponent(applicationId)}`,
    { status }
  );
  return response.data;
}
