import apiClient from "./apiClient";

/**
 * Retrieve active service categories from MongoDB via the FastAPI catalog endpoint.
 * Backend endpoint: GET /api/v1/service-categories
 *
 * @param {{ workerType?: string, workflowType?: string, limit?: number }} [options]
 * @returns {Promise<{ total_count: number, categories: Array<object> }>}
 */
export async function fetchServiceCategories(options = {}) {
  const params = {};
  if (typeof options.workerType === "string" && options.workerType.trim()) {
    params.worker_type = options.workerType.trim();
  }
  if (typeof options.workflowType === "string" && options.workflowType.trim()) {
    params.workflow_type = options.workflowType.trim();
  }
  if (typeof options.limit === "number" && Number.isInteger(options.limit)) {
    params.limit = options.limit;
  }

  const response = await apiClient.get("/api/v1/service-categories", { params });
  return response.data;
}

/**
 * Format category catalog HTTP errors safely for display.
 *
 * @param {unknown} error
 * @returns {string}
 */
export function formatCategoryApiError(error) {
  if (!error || typeof error !== "object") {
    return "Unable to load service categories right now.";
  }

  if (error.response) {
    const detail = error.response.data?.detail;
    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
    return `Service catalog request failed with status ${error.response.status}.`;
  }

  if (error.code === "ECONNABORTED") {
    return "Loading service categories timed out. Please retry.";
  }

  if (error.request) {
    return "Could not connect to the backend API to load live service categories.";
  }

  return error.message || "Unable to load service categories.";
}
