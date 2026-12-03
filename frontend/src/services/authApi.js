import apiClient from "./apiClient";

export function getDashboardPathForRole(role) {
  switch (role) {
    case "customer":
      return "/customer/dashboard";
    case "provider":
      return "/provider/dashboard";
    case "helper":
      return "/helper/dashboard";
    case "admin":
      return "/admin/dashboard";
    default:
      return "/";
  }
}

export async function loginAccount(payload) {
  const response = await apiClient.post("/api/v1/auth/login", payload);
  return response.data;
}

export async function registerAccount(payload) {
  const response = await apiClient.post("/api/v1/auth/register", payload);
  return response.data;
}

export async function logoutAccount() {
  const response = await apiClient.post("/api/v1/auth/logout");
  return response.data;
}

export async function fetchCurrentSession() {
  const response = await apiClient.get("/api/v1/auth/me");
  return response.data;
}

export function formatAuthApiError(error) {
  if (!error || typeof error !== "object") {
    return "An unexpected authentication error occurred.";
  }

  const response = error.response;
  if (response) {
    const detail = response.data?.detail;
    if (Array.isArray(detail) && detail.length > 0) {
      const msgs = detail
        .map((item) => {
          if (typeof item === "string") return item;
          if (item && typeof item === "object" && item.msg) {
            const loc = Array.isArray(item.loc)
              ? item.loc.filter((part) => part !== "body").join(".")
              : "";
            return loc ? `${loc}: ${item.msg}` : String(item.msg);
          }
          return null;
        })
        .filter(Boolean);
      if (msgs.length > 0) return msgs.join(" ");
    }

    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
    if (response.status === 401) return "Invalid credentials or expired session.";
    if (response.status === 403) return "Access denied for this account or role.";
    if (response.status === 409) return "An account with this email or phone already exists.";
    return `Authentication request failed (${response.status}).`;
  }

  if (error.request) {
    return "Could not reach the authentication server. Verify the backend is running.";
  }

  return error.message || "Authentication failed.";
}
