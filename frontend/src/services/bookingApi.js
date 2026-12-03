import apiClient from "./apiClient";

export async function createBooking(payload) {
  const response = await apiClient.post("/api/v1/bookings", payload);
  return response.data;
}

export async function fetchMyBookings(statusFilter = "") {
  const params = {};
  if (statusFilter) {
    params.status = statusFilter;
  }
  const response = await apiClient.get("/api/v1/bookings", { params });
  return response.data;
}

export async function performBookingAction(bookingId, action, reason = null) {
  const body = reason && reason.trim() ? { reason: reason.trim() } : {};
  const response = await apiClient.post(
    `/api/v1/bookings/${encodeURIComponent(bookingId)}/${encodeURIComponent(action)}`,
    body
  );
  return response.data;
}

export async function fetchMyNotifications(limit = 25) {
  const response = await apiClient.get("/api/v1/notifications", { params: { limit } });
  return response.data;
}

export async function markNotificationRead(notificationId) {
  const response = await apiClient.patch(
    `/api/v1/notifications/${encodeURIComponent(notificationId)}/read`
  );
  return response.data;
}

export async function submitBookingReview(payload) {
  const response = await apiClient.post("/api/v1/reviews", payload);
  return response.data;
}

export async function fetchMyReviews() {
  const response = await apiClient.get("/api/v1/reviews/me");
  return response.data;
}
