import apiClient from "./apiClient";

/**
 * Submit a customer_to_provider service request for Model 1 classification and persistence.
 * Backend endpoint: POST /api/v1/service-requests
 *
 * @param {object} payload - Validated ServiceRequestCreateRequest-shaped payload
 * @returns {Promise<object>} ServiceRequestIntakeResult returned by FastAPI
 */
export async function submitCustomerServiceRequest(payload) {
  const response = await apiClient.post("/api/v1/service-requests", payload);
  return response.data;
}

/**
 * Build a safe, user-facing error message from an Axios or FastAPI HTTP error.
 *
 * @param {unknown} error
 * @returns {string}
 */
export function formatServiceRequestApiError(error) {
  if (!error || typeof error !== "object") {
    return "An unexpected error occurred while submitting your request.";
  }

  const response = error.response;
  if (response) {
    const status = response.status;
    const detail = response.data?.detail;

    if (Array.isArray(detail) && detail.length > 0) {
      const messages = detail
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

      if (messages.length > 0) {
        return messages.join(" ");
      }
    }

    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }

    if (status === 503) {
      return "Service classification or database service is temporarily unavailable. Please retry shortly.";
    }
    if (status === 401 || status === 403) {
      return "Unable to authenticate the development customer session.";
    }
    return `Request failed with server status ${status}.`;
  }

  if (error.code === "ECONNABORTED") {
    return "The request timed out while waiting for the backend API.";
  }

  if (error.request) {
    return "Could not reach the backend API. Check that the backend server is running and CORS is enabled.";
  }

  return error.message || "Failed to submit service request.";
}
