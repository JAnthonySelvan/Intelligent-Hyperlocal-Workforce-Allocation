import apiClient from "./apiClient";

export async function fetchCustomerSummary() {
  const response = await apiClient.get("/api/v1/customers/me/summary");
  return response.data;
}

export async function fetchCustomerRequests(limit = 50) {
  const response = await apiClient.get("/api/v1/customers/me/requests", {
    params: { limit },
  });
  return response.data;
}

export async function updateCustomerProfile(payload) {
  const response = await apiClient.patch("/api/v1/customers/me/profile", payload);
  return response.data;
}

export async function fetchProviderSummary() {
  const response = await apiClient.get("/api/v1/providers/me/summary");
  return response.data;
}

export async function fetchProviderProfile() {
  const response = await apiClient.get("/api/v1/providers/me/profile");
  return response.data;
}

export async function updateProviderProfile(payload) {
  const response = await apiClient.patch("/api/v1/providers/me/profile", payload);
  return response.data;
}

export async function updateProviderAvailability(isAvailable) {
  const response = await apiClient.patch("/api/v1/providers/me/availability", {
    is_available: Boolean(isAvailable),
  });
  return response.data;
}
