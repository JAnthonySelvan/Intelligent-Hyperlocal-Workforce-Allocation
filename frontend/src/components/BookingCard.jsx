import StatusBadge from "./StatusBadge";

const BOOKING_STATUS_TONE = {
  pending_acceptance: "warning",
  accepted: "secondary",
  in_progress: "primary",
  completed: "success",
  rejected: "error",
  cancelled_by_requester: "error",
  cancelled_by_worker: "error",
  expired: "neutral",
};

function formatDateTime(isoString) {
  if (!isoString) return "Not scheduled";
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) return isoString;
  return parsed.toLocaleString();
}

export default function BookingCard({
  item,
  viewerRole,
  busyBookingId = null,
  onAction = null,
  onOpenReview = null,
}) {
  const booking = item?.booking || item;
  if (!booking) return null;

  const isBusy = busyBookingId === booking.id;
  const tone = BOOKING_STATUS_TONE[booking.status] || "neutral";
  const location = booking.service_location || {};
  const areaLabel = location.locality ? `${location.locality}, ${location.city}` : location.city;
  const peerLabel =
    viewerRole === "customer"
      ? `Provider: ${item.worker_name || booking.worker_id}`
      : `Customer: ${item.requester_name || booking.requester_id}`;

  return (
    <article className="record-row-card" data-testid="booking-card">
      <div className="record-row-top">
        <div>
          <p className="eyebrow">{booking.booking_code}</p>
          <h3 className="category-card-title">
            {item.selected_service_category || booking.canonical_category_key}
          </h3>
          {item.request_text && <p className="provider-area">{item.request_text}</p>}
        </div>
        <StatusBadge tone={tone}>{booking.status.replace(/_/g, " ")}</StatusBadge>
      </div>

      <div className="record-row-meta">
        <span>{peerLabel}</span>
        <span>
          Area: {areaLabel} ({location.location_zone})
        </span>
        <span>Duration: {booking.expected_duration_hours} hrs</span>
        <span>Start: {formatDateTime(booking.scheduled_start)}</span>
      </div>

      {location.address_unlocked && item.street_line && (
        <div className="category-hint-banner">
          Unlocked Street Address: <strong>{item.street_line}</strong>
          {item.postal_code ? ` (${item.postal_code})` : ""}
        </div>
      )}

      {!location.address_unlocked &&
        viewerRole === "provider" &&
        booking.status === "pending_acceptance" && (
          <p className="helper-text">
            Exact customer street address unlocks automatically once you accept this booking.
          </p>
        )}

      <div className="record-row-actions">
        {viewerRole === "customer" &&
          ["pending_acceptance", "accepted"].includes(booking.status) &&
          typeof onAction === "function" && (
            <button
              type="button"
              className="btn-secondary"
              disabled={isBusy}
              onClick={() => onAction(booking.id, "cancel")}
            >
              {isBusy ? "Updating..." : "Cancel Booking"}
            </button>
          )}

        {viewerRole === "customer" &&
          booking.status === "completed" &&
          !booking.reviewed_by_requester &&
          typeof onOpenReview === "function" && (
            <button
              type="button"
              className="btn-primary"
              disabled={isBusy}
              onClick={() => onOpenReview(booking)}
            >
              Leave Verified Review
            </button>
          )}

        {viewerRole === "customer" && booking.reviewed_by_requester && (
          <StatusBadge tone="success">Reviewed</StatusBadge>
        )}

        {viewerRole === "provider" &&
          booking.status === "pending_acceptance" &&
          typeof onAction === "function" && (
            <>
              <button
                type="button"
                className="btn-primary"
                disabled={isBusy}
                onClick={() => onAction(booking.id, "accept")}
              >
                {isBusy ? "Updating..." : "Accept Request"}
              </button>
              <button
                type="button"
                className="btn-secondary"
                disabled={isBusy}
                onClick={() => onAction(booking.id, "reject")}
              >
                Reject
              </button>
            </>
          )}

        {viewerRole === "provider" &&
          booking.status === "accepted" &&
          typeof onAction === "function" && (
            <button
              type="button"
              className="btn-primary"
              disabled={isBusy}
              onClick={() => onAction(booking.id, "start")}
            >
              {isBusy ? "Updating..." : "Start Work"}
            </button>
          )}

        {viewerRole === "provider" &&
          booking.status === "in_progress" &&
          typeof onAction === "function" && (
            <button
              type="button"
              className="btn-primary"
              disabled={isBusy}
              onClick={() => onAction(booking.id, "complete")}
            >
              {isBusy ? "Updating..." : "Mark Completed"}
            </button>
          )}
      </div>
    </article>
  );
}
