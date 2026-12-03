import { useState } from "react";

const INITIAL_FORM_STATE = {
  requestText: "",
  taskComplexity: "",
  urgency: "",
  expectedDurationHours: "",
  numberOfWorkers: "1",
  materialRequired: "",
  scheduledStart: "",
  scheduledEnd: "",
  city: "",
  locality: "",
  postalCode: "",
  streetLine: "",
  locationZone: "",
  latitude: "",
  longitude: "",
};

const POSTAL_CODE_REGEX = /^[A-Za-z0-9 -]{3,20}$/;

function collapseWhitespace(value) {
  return value.trim().replace(/\s+/g, " ");
}

function validateAndBuildPayload(form) {
  const errors = {};
  const cleanedText = collapseWhitespace(form.requestText);
  if (cleanedText.length < 2 || cleanedText.length > 2000) {
    errors.requestText = "Please describe your problem using 2 to 2000 characters.";
  }

  if (!["Low", "Medium", "High"].includes(form.taskComplexity)) {
    errors.taskComplexity = "Please select task complexity.";
  }

  if (!["Normal", "Urgent", "Emergency"].includes(form.urgency)) {
    errors.urgency = "Please select urgency level.";
  }

  const duration = Number(form.expectedDurationHours);
  if (
    form.expectedDurationHours.trim() === "" ||
    !Number.isFinite(duration) ||
    duration <= 0 ||
    duration > 72
  ) {
    errors.expectedDurationHours = "Expected duration must be greater than 0 and up to 72 hours.";
  }

  const workers = Number(form.numberOfWorkers);
  if (!Number.isInteger(workers) || workers < 1 || workers > 50) {
    errors.numberOfWorkers = "Number of workers must be a whole number between 1 and 50.";
  }

  if (form.materialRequired !== "true" && form.materialRequired !== "false") {
    errors.materialRequired = "Please indicate whether materials are required.";
  }

  if (!form.scheduledStart) {
    errors.scheduledStart = "Preferred start date and time is required.";
  }
  const parsedStart = form.scheduledStart ? new Date(form.scheduledStart) : null;
  if (form.scheduledStart && (!parsedStart || Number.isNaN(parsedStart.getTime()))) {
    errors.scheduledStart = "Please provide a valid start date and time.";
  }

  let parsedEnd = null;
  if (form.scheduledEnd) {
    parsedEnd = new Date(form.scheduledEnd);
    if (Number.isNaN(parsedEnd.getTime())) {
      errors.scheduledEnd = "Please provide a valid end date and time.";
    } else if (parsedStart && !Number.isNaN(parsedStart.getTime()) && parsedEnd <= parsedStart) {
      errors.scheduledEnd = "End date and time must be after start date and time.";
    }
  }

  const cleanedCity = collapseWhitespace(form.city);
  if (cleanedCity.length < 1 || cleanedCity.length > 100) {
    errors.city = "City is required (1 to 100 characters).";
  }

  if (!["Urban", "Semi-Urban", "Rural"].includes(form.locationZone)) {
    errors.locationZone = "Please select a location zone.";
  }

  const cleanedLocality = collapseWhitespace(form.locality);
  if (cleanedLocality.length > 100) {
    errors.locality = "Locality cannot exceed 100 characters.";
  }

  const cleanedPostalCode = collapseWhitespace(form.postalCode);
  if (cleanedPostalCode && !POSTAL_CODE_REGEX.test(cleanedPostalCode)) {
    errors.postalCode = "Postal code must be 3 to 20 alphanumeric characters, spaces, or hyphens.";
  }

  const cleanedStreet = collapseWhitespace(form.streetLine);
  if (cleanedStreet.length > 200) {
    errors.streetLine = "Street line cannot exceed 200 characters.";
  }

  const lat = Number(form.latitude);
  if (form.latitude.trim() === "" || !Number.isFinite(lat) || lat < -90 || lat > 90) {
    errors.latitude = "Latitude must be a number between -90 and 90.";
  }

  const lon = Number(form.longitude);
  if (form.longitude.trim() === "" || !Number.isFinite(lon) || lon < -180 || lon > 180) {
    errors.longitude = "Longitude must be a number between -180 and 180.";
  }

  if (Object.keys(errors).length > 0) {
    return { errors, payload: null };
  }

  const payload = {
    workflow_type: "customer_to_provider",
    request_text: cleanedText,
    task_complexity: form.taskComplexity,
    expected_duration_hours: duration,
    number_of_workers: workers,
    urgency: form.urgency,
    material_required: form.materialRequired === "true",
    location: {
      type: "Point",
      coordinates: [lon, lat],
    },
    address: {
      city: cleanedCity,
      locality: cleanedLocality || null,
      postal_code: cleanedPostalCode || null,
      street_line: cleanedStreet || null,
      location_zone: form.locationZone,
    },
    scheduled_start: parsedStart.toISOString(),
    ...(parsedEnd ? { scheduled_end: parsedEnd.toISOString() } : {}),
  };

  return { errors: {}, payload };
}

export default function ServiceRequestForm({ onSubmit, isSubmitting, apiError }) {
  const [form, setForm] = useState(INITIAL_FORM_STATE);
  const [fieldErrors, setFieldErrors] = useState({});
  const [geoStatus, setGeoStatus] = useState("");
  const [isLocating, setIsLocating] = useState(false);

  const handleFieldChange = (event) => {
    const { name, value } = event.target;
    setForm((prev) => ({ ...prev, [name]: value }));
    if (fieldErrors[name]) {
      setFieldErrors((prev) => {
        const next = { ...prev };
        delete next[name];
        return next;
      });
    }
  };

  const handleUseCurrentLocation = () => {
    if (!navigator.geolocation) {
      setGeoStatus("Geolocation is not supported by this browser. Enter coordinates manually.");
      return;
    }
    setIsLocating(true);
    setGeoStatus("Retrieving current GPS coordinates...");
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setForm((prev) => ({
          ...prev,
          latitude: position.coords.latitude.toFixed(6),
          longitude: position.coords.longitude.toFixed(6),
        }));
        setFieldErrors((prev) => {
          const next = { ...prev };
          delete next.latitude;
          delete next.longitude;
          return next;
        });
        setGeoStatus("Location coordinates populated from browser.");
        setIsLocating(false);
      },
      () => {
        setGeoStatus("Unable to read browser location permission. Enter coordinates manually.");
        setIsLocating(false);
      },
      { enableHighAccuracy: false, timeout: 8000 }
    );
  };

  const handleFormSubmit = async (event) => {
    event.preventDefault();
    const { errors, payload } = validateAndBuildPayload(form);
    if (Object.keys(errors).length > 0 || !payload) {
      setFieldErrors(errors);
      return;
    }
    setFieldErrors({});
    await onSubmit(payload);
  };

  return (
    <form className="card form-card" onSubmit={handleFormSubmit} noValidate>
      <div className="section-block">
        <label className="field-label required" htmlFor="requestText">
          Describe your service problem
        </label>
        <textarea
          id="requestText"
          name="requestText"
          rows={4}
          className={`input-control textarea-control ${fieldErrors.requestText ? "has-error" : ""}`}
          placeholder="My ceiling fan is not working"
          value={form.requestText}
          onChange={handleFieldChange}
          disabled={isSubmitting}
          required
        />
        <div className="field-meta">
          <span className="helper-text">
            Describe the issue clearly in English or Tanglish (2 to 2000 characters).
          </span>
          <span className="helper-text">{form.requestText.trim().length} / 2000</span>
        </div>
        {fieldErrors.requestText && <p className="field-error">{fieldErrors.requestText}</p>}
      </div>

      <fieldset className="fieldset-group">
        <legend className="fieldset-title">Job Requirements</legend>
        <div className="grid-two">
          <div className="field-group">
            <label className="field-label required" htmlFor="taskComplexity">
              Task Complexity
            </label>
            <select
              id="taskComplexity"
              name="taskComplexity"
              className={`input-control ${fieldErrors.taskComplexity ? "has-error" : ""}`}
              value={form.taskComplexity}
              onChange={handleFieldChange}
              disabled={isSubmitting}
              required
            >
              <option value="">Select complexity</option>
              <option value="Low">Low</option>
              <option value="Medium">Medium</option>
              <option value="High">High</option>
            </select>
            {fieldErrors.taskComplexity && (
              <p className="field-error">{fieldErrors.taskComplexity}</p>
            )}
          </div>

          <div className="field-group">
            <label className="field-label required" htmlFor="urgency">
              Urgency
            </label>
            <select
              id="urgency"
              name="urgency"
              className={`input-control ${fieldErrors.urgency ? "has-error" : ""}`}
              value={form.urgency}
              onChange={handleFieldChange}
              disabled={isSubmitting}
              required
            >
              <option value="">Select urgency</option>
              <option value="Normal">Normal</option>
              <option value="Urgent">Urgent</option>
              <option value="Emergency">Emergency</option>
            </select>
            {fieldErrors.urgency && <p className="field-error">{fieldErrors.urgency}</p>}
          </div>

          <div className="field-group">
            <label className="field-label required" htmlFor="expectedDurationHours">
              Expected Duration (hours)
            </label>
            <input
              id="expectedDurationHours"
              name="expectedDurationHours"
              type="number"
              min="0.5"
              max="72"
              step="0.5"
              className={`input-control ${fieldErrors.expectedDurationHours ? "has-error" : ""}`}
              placeholder="e.g., 2"
              value={form.expectedDurationHours}
              onChange={handleFieldChange}
              disabled={isSubmitting}
              required
            />
            {fieldErrors.expectedDurationHours && (
              <p className="field-error">{fieldErrors.expectedDurationHours}</p>
            )}
          </div>

          <div className="field-group">
            <label className="field-label required" htmlFor="materialRequired">
              Materials Required
            </label>
            <select
              id="materialRequired"
              name="materialRequired"
              className={`input-control ${fieldErrors.materialRequired ? "has-error" : ""}`}
              value={form.materialRequired}
              onChange={handleFieldChange}
              disabled={isSubmitting}
              required
            >
              <option value="">Select option</option>
              <option value="true">Yes (Professional brings supplies)</option>
              <option value="false">No (Customer supplies materials)</option>
            </select>
            {fieldErrors.materialRequired && (
              <p className="field-error">{fieldErrors.materialRequired}</p>
            )}
          </div>
        </div>
      </fieldset>

      <fieldset className="fieldset-group">
        <legend className="fieldset-title">Preferred Schedule</legend>
        <div className="grid-two">
          <div className="field-group">
            <label className="field-label required" htmlFor="scheduledStart">
              Preferred Start Time
            </label>
            <input
              id="scheduledStart"
              name="scheduledStart"
              type="datetime-local"
              className={`input-control ${fieldErrors.scheduledStart ? "has-error" : ""}`}
              value={form.scheduledStart}
              onChange={handleFieldChange}
              disabled={isSubmitting}
              required
            />
            {fieldErrors.scheduledStart && (
              <p className="field-error">{fieldErrors.scheduledStart}</p>
            )}
          </div>

          <div className="field-group">
            <label className="field-label" htmlFor="scheduledEnd">
              Preferred End Time (Optional)
            </label>
            <input
              id="scheduledEnd"
              name="scheduledEnd"
              type="datetime-local"
              className={`input-control ${fieldErrors.scheduledEnd ? "has-error" : ""}`}
              value={form.scheduledEnd}
              onChange={handleFieldChange}
              disabled={isSubmitting}
            />
            {fieldErrors.scheduledEnd && <p className="field-error">{fieldErrors.scheduledEnd}</p>}
          </div>
        </div>
      </fieldset>

      <fieldset className="fieldset-group">
        <div className="legend-row">
          <legend className="fieldset-title">Service Location</legend>
          <button
            type="button"
            className="btn-secondary"
            onClick={handleUseCurrentLocation}
            disabled={isSubmitting || isLocating}
          >
            {isLocating ? "Locating..." : "Use My Current Location"}
          </button>
        </div>
        {geoStatus && <p className="helper-text geo-note">{geoStatus}</p>}

        <div className="grid-two">
          <div className="field-group">
            <label className="field-label required" htmlFor="city">
              City
            </label>
            <input
              id="city"
              name="city"
              type="text"
              className={`input-control ${fieldErrors.city ? "has-error" : ""}`}
              placeholder="e.g., Chennai"
              value={form.city}
              onChange={handleFieldChange}
              disabled={isSubmitting}
              required
            />
            {fieldErrors.city && <p className="field-error">{fieldErrors.city}</p>}
          </div>

          <div className="field-group">
            <label className="field-label required" htmlFor="locationZone">
              Location Zone
            </label>
            <select
              id="locationZone"
              name="locationZone"
              className={`input-control ${fieldErrors.locationZone ? "has-error" : ""}`}
              value={form.locationZone}
              onChange={handleFieldChange}
              disabled={isSubmitting}
              required
            >
              <option value="">Select zone</option>
              <option value="Urban">Urban</option>
              <option value="Semi-Urban">Semi-Urban</option>
              <option value="Rural">Rural</option>
            </select>
            {fieldErrors.locationZone && <p className="field-error">{fieldErrors.locationZone}</p>}
          </div>

          <div className="field-group">
            <label className="field-label required" htmlFor="latitude">
              Latitude
            </label>
            <input
              id="latitude"
              name="latitude"
              type="number"
              step="any"
              min="-90"
              max="90"
              className={`input-control ${fieldErrors.latitude ? "has-error" : ""}`}
              placeholder="e.g., 13.0102"
              value={form.latitude}
              onChange={handleFieldChange}
              disabled={isSubmitting}
              required
            />
            {fieldErrors.latitude && <p className="field-error">{fieldErrors.latitude}</p>}
          </div>

          <div className="field-group">
            <label className="field-label required" htmlFor="longitude">
              Longitude
            </label>
            <input
              id="longitude"
              name="longitude"
              type="number"
              step="any"
              min="-180"
              max="180"
              className={`input-control ${fieldErrors.longitude ? "has-error" : ""}`}
              placeholder="e.g., 80.2496"
              value={form.longitude}
              onChange={handleFieldChange}
              disabled={isSubmitting}
              required
            />
            {fieldErrors.longitude && <p className="field-error">{fieldErrors.longitude}</p>}
          </div>

          <div className="field-group">
            <label className="field-label" htmlFor="locality">
              Locality (Optional)
            </label>
            <input
              id="locality"
              name="locality"
              type="text"
              className={`input-control ${fieldErrors.locality ? "has-error" : ""}`}
              placeholder="e.g., Guindy"
              value={form.locality}
              onChange={handleFieldChange}
              disabled={isSubmitting}
            />
            {fieldErrors.locality && <p className="field-error">{fieldErrors.locality}</p>}
          </div>

          <div className="field-group">
            <label className="field-label" htmlFor="postalCode">
              Postal Code (Optional)
            </label>
            <input
              id="postalCode"
              name="postalCode"
              type="text"
              className={`input-control ${fieldErrors.postalCode ? "has-error" : ""}`}
              placeholder="e.g., 600032"
              value={form.postalCode}
              onChange={handleFieldChange}
              disabled={isSubmitting}
            />
            {fieldErrors.postalCode && <p className="field-error">{fieldErrors.postalCode}</p>}
          </div>
        </div>

        <div className="field-group full-width-top">
          <label className="field-label" htmlFor="streetLine">
            Street Address (Optional)
          </label>
          <input
            id="streetLine"
            name="streetLine"
            type="text"
            className={`input-control ${fieldErrors.streetLine ? "has-error" : ""}`}
            placeholder="e.g., 14 Sample Cross Street"
            value={form.streetLine}
            onChange={handleFieldChange}
            disabled={isSubmitting}
          />
          {fieldErrors.streetLine && <p className="field-error">{fieldErrors.streetLine}</p>}
        </div>
      </fieldset>

      {apiError && (
        <div className="alert alert-error" role="alert">
          <strong>Request could not be processed:</strong> {apiError}
        </div>
      )}

      <div className="form-actions">
        <button type="submit" className="btn-primary" disabled={isSubmitting}>
          {isSubmitting ? "Classifying Request..." : "Find Professionals"}
        </button>
      </div>
    </form>
  );
}
