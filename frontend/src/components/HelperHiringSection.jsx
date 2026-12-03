import { useCallback, useEffect, useState } from "react";
import EmptyState from "./EmptyState";
import ErrorMessage from "./ErrorMessage";
import LoadingSkeleton from "./LoadingSkeleton";
import StatusBadge from "./StatusBadge";
import {
  createHelperRequirement,
  evaluateHelpersWithModel3,
  fetchMyHelperRequirements,
  fetchRequirementApplications,
  inviteHelperToRequirement,
  transitionHelperApplication,
} from "../services/helperWorkflowApi";
import { formatServiceRequestApiError, requestPriceEstimate } from "../services/serviceRequestApi";

const C2H_SKILLS = [
  { key: "loading_and_unloading", label: "Loading and Unloading" },
  { key: "furniture_moving", label: "Furniture Moving" },
  { key: "packing_assistance", label: "Packing Assistance" },
  { key: "cleaning_assistance", label: "Cleaning Assistance" },
  { key: "gardening", label: "Gardening" },
  { key: "event_setup", label: "Event Setup" },
  { key: "general_labour", label: "General Labour" },
];

const P2H_SKILLS = [
  { key: "construction_assistance", label: "Construction Assistance" },
  { key: "painting_assistance", label: "Painting Assistance" },
  { key: "loading_and_unloading", label: "Loading and Unloading" },
  { key: "cleaning_assistance", label: "Cleaning Assistance" },
  { key: "event_setup", label: "Event Setup" },
  { key: "general_labour", label: "General Labour" },
];

function buildDefaultSchedule() {
  const start = new Date(Date.now() + 24 * 60 * 60 * 1000);
  start.setMinutes(0, 0, 0);
  const end = new Date(start.getTime() + 3 * 60 * 60 * 1000);
  return {
    startIso: start.toISOString().slice(0, 16),
    endIso: end.toISOString().slice(0, 16),
  };
}

export default function HelperHiringSection({
  workflowType = "customer_to_helper",
  onBookingCreated = null,
}) {
  const skillOptions = workflowType === "provider_to_helper" ? P2H_SKILLS : C2H_SKILLS;
  const defaults = buildDefaultSchedule();

  const [requirements, setRequirements] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [skillKey, setSkillKey] = useState(skillOptions[0].key);
  const [workersCount, setWorkersCount] = useState("1");
  const [complexity, setComplexity] = useState("Medium");
  const [durationHours, setDurationHours] = useState("3");
  const [urgency, setUrgency] = useState("Normal");
  const [materialRequired, setMaterialRequired] = useState(false);
  const [city, setCity] = useState("Chennai");
  const [locality, setLocality] = useState("Adyar");
  const [locationZone, setLocationZone] = useState("Urban");
  const [streetLine, setStreetLine] = useState("14 Gandhi Nagar 2nd Main Rd");
  const [postalCode, setPostalCode] = useState("600020");
  const [latitude, setLatitude] = useState("13.0067");
  const [longitude, setLongitude] = useState("80.2565");
  const [scheduledStart, setScheduledStart] = useState(defaults.startIso);
  const [scheduledEnd, setScheduledEnd] = useState(defaults.endIso);
  const [isPosting, setIsPosting] = useState(false);

  const [priceEstimate, setPriceEstimate] = useState(null);
  const [estimatingPrice, setEstimatingPrice] = useState(false);

  const [activeReqId, setActiveReqId] = useState(null);
  const [evaluationResult, setEvaluationResult] = useState(null);
  const [evaluating, setEvaluating] = useState(false);
  const [applications, setApplications] = useState([]);
  const [loadingApps, setLoadingApps] = useState(false);
  const [busyActionId, setBusyActionId] = useState(null);

  const loadRequirements = useCallback(async () => {
    setIsLoading(true);
    setError("");
    try {
      const list = await fetchMyHelperRequirements();
      const filtered = Array.isArray(list)
        ? list.filter((item) => item.workflow_type === workflowType)
        : [];
      setRequirements(filtered);
    } catch (err) {
      setError(formatServiceRequestApiError(err));
    } finally {
      setIsLoading(false);
    }
  }, [workflowType]);

  useEffect(() => {
    loadRequirements();
  }, [loadRequirements]);

  const handlePreviewPrice = async () => {
    setEstimatingPrice(true);
    setError("");
    try {
      const est = await requestPriceEstimate({
        workflow_type: workflowType,
        service_category: skillKey,
        task_complexity: complexity,
        expected_duration_hours: Number(durationHours) || 2,
        number_of_workers: Number(workersCount) || 1,
        urgency,
        location_zone: locationZone,
        material_required: materialRequired,
      });
      setPriceEstimate(est);
    } catch (err) {
      setPriceEstimate(null);
      setError(formatServiceRequestApiError(err));
    } finally {
      setEstimatingPrice(false);
    }
  };

  const handleCreateRequirement = async (event) => {
    event.preventDefault();
    setIsPosting(true);
    setError("");
    setNotice("");
    try {
      const created = await createHelperRequirement({
        workflow_type: workflowType,
        title: title.trim(),
        description: description.trim(),
        required_skill_key: skillKey,
        number_of_workers: Number(workersCount),
        task_complexity: complexity,
        expected_duration_hours: Number(durationHours),
        urgency,
        material_required: materialRequired,
        location: {
          type: "Point",
          coordinates: [Number(longitude), Number(latitude)],
        },
        address: {
          city: city.trim(),
          locality: locality.trim() || null,
          location_zone: locationZone,
          street_line: streetLine.trim(),
          postal_code: postalCode.trim() || null,
        },
        scheduled_start: new Date(scheduledStart).toISOString(),
        scheduled_end: new Date(scheduledEnd).toISOString(),
      });
      setNotice(`Posted helper requirement "${created.title}". Now evaluate nearby helpers with Model 3 or await applications.`);
      setTitle("");
      setDescription("");
      await loadRequirements();
      setActiveReqId(created.id);
    } catch (err) {
      setError(formatServiceRequestApiError(err));
    } finally {
      setIsPosting(false);
    }
  };

  const handleEvaluateHelpers = async (reqId) => {
    setActiveReqId(reqId);
    setEvaluating(true);
    setError("");
    try {
      const res = await evaluateHelpersWithModel3(reqId, 25);
      setEvaluationResult(res);
    } catch (err) {
      setEvaluationResult(null);
      setError(formatServiceRequestApiError(err));
    } finally {
      setEvaluating(false);
    }
  };

  const handleLoadApplications = async (reqId) => {
    setActiveReqId(reqId);
    setLoadingApps(true);
    setError("");
    try {
      const items = await fetchRequirementApplications(reqId);
      setApplications(Array.isArray(items) ? items : []);
    } catch (err) {
      setApplications([]);
      setError(formatServiceRequestApiError(err));
    } finally {
      setLoadingApps(false);
    }
  };

  const handleInviteHelper = async (reqId, helperId) => {
    setBusyActionId(helperId);
    setError("");
    setNotice("");
    try {
      await inviteHelperToRequirement(reqId, helperId, "Selected from Model 3 suitability evaluation.");
      setNotice("Invitation sent cleanly to helper.");
      await handleLoadApplications(reqId);
    } catch (err) {
      setError(formatServiceRequestApiError(err));
    } finally {
      setBusyActionId(null);
    }
  };

  const handleTransitionApplication = async (reqId, appId, status) => {
    setBusyActionId(appId);
    setError("");
    setNotice("");
    try {
      const updated = await transitionHelperApplication(appId, status);
      setNotice(
        updated.booking_id
          ? `Helper application accepted and booking created cleanly.`
          : `Application updated to ${updated.status}.`
      );
      await loadRequirements();
      await handleLoadApplications(reqId);
      if (status === "accepted") {
        onBookingCreated?.();
      }
    } catch (err) {
      setError(formatServiceRequestApiError(err));
    } finally {
      setBusyActionId(null);
    }
  };

  return (
    <div className="dashboard-records-list">
      {error && <ErrorMessage title="Helper Hiring Notice" message={error} />}
      {notice && (
        <div className="persisted-banner" role="status">
          <span>{notice}</span>
        </div>
      )}

      <form className="card form-card" onSubmit={handleCreateRequirement}>
        <div className="section-header-row">
          <div>
            <h2 className="result-title">
              {workflowType === "provider_to_helper"
                ? "Post Provider-to-Helper Support Request"
                : "Post Customer-to-Helper Task Request"}
            </h2>
            <p className="provider-area">
              Find nearby verified helpers evaluated with Model 3 Random Forest suitability scoring.
            </p>
          </div>
          <button
            type="button"
            className="btn-secondary"
            disabled={estimatingPrice}
            onClick={handlePreviewPrice}
          >
            {estimatingPrice ? "Estimating..." : "Preview Advisory Price (Model 4)"}
          </button>
        </div>

        {priceEstimate && (
          <div className="category-hint-banner" role="status">
            <strong>Model 4 Advisory Estimate:</strong> INR {priceEstimate.estimated_price} (
            {priceEstimate.service_category_label}, {priceEstimate.model}) —{" "}
            <span>{priceEstimate.research_note}</span>
          </div>
        )}

        <div className="grid-two">
          <div className="field-group">
            <label className="field-label required" htmlFor={`hrTitle-${workflowType}`}>
              Requirement Title
            </label>
            <input
              id={`hrTitle-${workflowType}`}
              type="text"
              className="input-control"
              minLength={5}
              placeholder="e.g., Shift furniture cartons to first floor"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              required
            />
          </div>
          <div className="field-group">
            <label className="field-label required" htmlFor={`hrSkill-${workflowType}`}>
              Required Helper Skill
            </label>
            <select
              id={`hrSkill-${workflowType}`}
              className="input-control"
              value={skillKey}
              onChange={(e) => setSkillKey(e.target.value)}
            >
              {skillOptions.map((opt) => (
                <option key={opt.key} value={opt.key}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="field-group">
          <label className="field-label required" htmlFor={`hrDesc-${workflowType}`}>
            Task Description
          </label>
          <textarea
            id={`hrDesc-${workflowType}`}
            rows={2}
            className="input-control"
            minLength={10}
            placeholder="Describe lifting weight, tools needed, floor access, or site notes."
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            required
          />
        </div>

        <div className="grid-two">
          <div className="field-group">
            <label className="field-label" htmlFor={`hrCount-${workflowType}`}>
              Helpers Needed
            </label>
            <input
              id={`hrCount-${workflowType}`}
              type="number"
              min={1}
              max={20}
              className="input-control"
              value={workersCount}
              onChange={(e) => setWorkersCount(e.target.value)}
              required
            />
          </div>
          <div className="field-group">
            <label className="field-label" htmlFor={`hrHours-${workflowType}`}>
              Expected Hours
            </label>
            <input
              id={`hrHours-${workflowType}`}
              type="number"
              step="0.5"
              min={0.5}
              max={24}
              className="input-control"
              value={durationHours}
              onChange={(e) => setDurationHours(e.target.value)}
              required
            />
          </div>
        </div>

        <div className="grid-two">
          <div className="field-group">
            <label className="field-label" htmlFor={`hrComplex-${workflowType}`}>
              Complexity
            </label>
            <select
              id={`hrComplex-${workflowType}`}
              className="input-control"
              value={complexity}
              onChange={(e) => setComplexity(e.target.value)}
            >
              <option value="Low">Low</option>
              <option value="Medium">Medium</option>
              <option value="High">High</option>
            </select>
          </div>
          <div className="field-group">
            <label className="field-label" htmlFor={`hrUrgency-${workflowType}`}>
              Urgency
            </label>
            <select
              id={`hrUrgency-${workflowType}`}
              className="input-control"
              value={urgency}
              onChange={(e) => setUrgency(e.target.value)}
            >
              <option value="Normal">Normal</option>
              <option value="Urgent">Urgent</option>
              <option value="Emergency">Emergency</option>
            </select>
          </div>
        </div>

        <div className="grid-two">
          <div className="field-group">
            <label className="field-label required" htmlFor={`hrCity-${workflowType}`}>
              City
            </label>
            <input
              id={`hrCity-${workflowType}`}
              type="text"
              className="input-control"
              value={city}
              onChange={(e) => setCity(e.target.value)}
              required
            />
          </div>
          <div className="field-group">
            <label className="field-label" htmlFor={`hrLocality-${workflowType}`}>
              Locality &amp; Zone
            </label>
            <div className="record-row-actions">
              <input
                id={`hrLocality-${workflowType}`}
                type="text"
                className="input-control"
                value={locality}
                onChange={(e) => setLocality(e.target.value)}
              />
              <select
                className="input-control"
                value={locationZone}
                onChange={(e) => setLocationZone(e.target.value)}
              >
                <option value="Urban">Urban</option>
                <option value="Semi-Urban">Semi-Urban</option>
                <option value="Rural">Rural</option>
              </select>
            </div>
          </div>
        </div>

        <div className="grid-two">
          <div className="field-group">
            <label className="field-label required" htmlFor={`hrStreet-${workflowType}`}>
              Street Address (Hidden until Booking Confirmed)
            </label>
            <input
              id={`hrStreet-${workflowType}`}
              type="text"
              className="input-control"
              value={streetLine}
              onChange={(e) => setStreetLine(e.target.value)}
              required
            />
          </div>
          <div className="field-group">
            <label className="field-label" htmlFor={`hrPostal-${workflowType}`}>
              Postal Code
            </label>
            <input
              id={`hrPostal-${workflowType}`}
              type="text"
              className="input-control"
              value={postalCode}
              onChange={(e) => setPostalCode(e.target.value)}
            />
          </div>
        </div>

        <div className="grid-two">
          <div className="field-group">
            <label className="field-label" htmlFor={`hrLat-${workflowType}`}>
              Latitude / Longitude
            </label>
            <div className="record-row-actions">
              <input
                id={`hrLat-${workflowType}`}
                type="number"
                step="any"
                className="input-control"
                value={latitude}
                onChange={(e) => setLatitude(e.target.value)}
                required
              />
              <input
                type="number"
                step="any"
                className="input-control"
                value={longitude}
                onChange={(e) => setLongitude(e.target.value)}
                required
              />
            </div>
          </div>
          <div className="field-group">
            <label className="field-label" htmlFor={`hrStart-${workflowType}`}>
              Scheduled Window
            </label>
            <div className="record-row-actions">
              <input
                id={`hrStart-${workflowType}`}
                type="datetime-local"
                className="input-control"
                value={scheduledStart}
                onChange={(e) => setScheduledStart(e.target.value)}
                required
              />
              <input
                type="datetime-local"
                className="input-control"
                value={scheduledEnd}
                onChange={(e) => setScheduledEnd(e.target.value)}
                required
              />
            </div>
          </div>
        </div>

        <label className="checkbox-inline">
          <input
            type="checkbox"
            checked={materialRequired}
            onChange={(e) => setMaterialRequired(e.target.checked)}
          />
          <span>Tools / moving materials required</span>
        </label>

        <div className="form-actions">
          <button type="submit" className="btn-primary" disabled={isPosting}>
            {isPosting ? "Posting Requirement..." : "Publish Helper Requirement"}
          </button>
        </div>
      </form>

      {isLoading ? (
        <LoadingSkeleton count={2} columnsClass="dashboard-records-list" />
      ) : requirements.length === 0 ? (
        <EmptyState
          title="No Helper Requirements Posted Yet"
          message="Publish a requirement above to discover verified nearby helpers using ML Model 3."
        />
      ) : (
        requirements.map((req) => (
          <article key={req.id} className="record-row-card">
            <div className="record-row-top">
              <div>
                <h3 className="category-card-title">{req.title}</h3>
                <p className="provider-area">
                  {req.required_skill_label} · {req.address?.locality ? `${req.address.locality}, ` : ""}
                  {req.address?.city}
                </p>
              </div>
              <StatusBadge tone={req.status === "filled" ? "success" : "secondary"}>
                {req.filled_workers_count} / {req.number_of_workers} filled ({req.status})
              </StatusBadge>
            </div>
            <p className="provider-bio">{req.description}</p>
            <div className="record-row-actions">
              <button
                type="button"
                className="btn-primary"
                onClick={() => handleEvaluateHelpers(req.id)}
              >
                Evaluate Nearby Helpers (Model 3)
              </button>
              <button
                type="button"
                className="btn-secondary"
                onClick={() => handleLoadApplications(req.id)}
              >
                Review Applicants &amp; Invites
              </button>
            </div>

            {activeReqId === req.id && evaluating && (
              <LoadingSkeleton count={2} columnsClass="providers-grid" />
            )}

            {activeReqId === req.id && !evaluating && evaluationResult?.requirement_id === req.id && (
              <div className="dashboard-records-list">
                <div className="category-hint-banner">
                  <strong>Model 3 Helper Suitability:</strong> {evaluationResult.research_note}
                </div>
                {evaluationResult.candidates.length === 0 ? (
                  <EmptyState
                    title="No Nearby Verified Helpers Found"
                    message="No verified available helpers matching this skill were found inside 25 km."
                  />
                ) : (
                  <div className="providers-grid">
                    {evaluationResult.candidates.map((cand) => (
                      <div key={cand.profile_id} className="provider-card">
                        <div className="provider-card-header">
                          <div>
                            <h4 className="provider-name">{cand.display_name}</h4>
                            <p className="provider-area">
                              {cand.locality ? `${cand.locality}, ` : ""}
                              {cand.city} · {cand.distance_km} km away
                            </p>
                          </div>
                          <StatusBadge
                            tone={
                              cand.suitability === "Suitable"
                                ? "success"
                                : cand.suitability === "Unsuitable"
                                  ? "warning"
                                  : "secondary"
                            }
                          >
                            {cand.suitability_probability !== null
                              ? `${Math.round(cand.suitability_probability * 100)}% ${cand.suitability}`
                              : "Deterministic Filter"}
                          </StatusBadge>
                        </div>
                        <div className="record-row-meta">
                          <span>Skill Match: {Math.round(cand.deterministic_skill_match * 100)}%</span>
                          <span>Experience: {cand.experience_years} yrs</span>
                          <span>Capacity: {cand.remaining_capacity} open</span>
                        </div>
                        {cand.explanation_factors.length > 0 && (
                          <div className="skills-list">
                            {cand.explanation_factors.map((f) => (
                              <span key={f} className="skill-chip">
                                {f}
                              </span>
                            ))}
                          </div>
                        )}
                        <div className="provider-select-action">
                          <button
                            type="button"
                            className="btn-primary provider-book-btn"
                            disabled={busyActionId === cand.helper_id}
                            onClick={() => handleInviteHelper(req.id, cand.helper_id)}
                          >
                            {busyActionId === cand.helper_id ? "Sending..." : "Invite Helper"}
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {activeReqId === req.id && loadingApps && (
              <LoadingSkeleton count={1} columnsClass="dashboard-records-list" />
            )}

            {activeReqId === req.id && !loadingApps && applications.length > 0 && (
              <div className="dashboard-records-list">
                <h4 className="result-title">Applications &amp; Invitations</h4>
                {applications.map((item) => {
                  const app = item.application;
                  return (
                    <div key={app.id} className="record-row-card">
                      <div className="record-row-top">
                        <div>
                          <strong>{item.helper_name || app.helper_id}</strong>{" "}
                          <span className="helper-text">({app.initiator_type})</span>
                          {app.cover_note && <p className="provider-area">{app.cover_note}</p>}
                        </div>
                        <StatusBadge
                          tone={
                            app.status === "accepted"
                              ? "success"
                              : app.status === "rejected"
                                ? "error"
                                : "warning"
                          }
                        >
                          {app.status}
                        </StatusBadge>
                      </div>
                      {app.match_snapshot?.suitability_probability !== null &&
                        app.match_snapshot?.suitability_probability !== undefined && (
                          <p className="helper-text">
                            Model 3 Suitability:{" "}
                            {Math.round(app.match_snapshot.suitability_probability * 100)}% ·{" "}
                            {app.match_snapshot.distance_km} km away
                          </p>
                        )}
                      {["pending", "shortlisted"].includes(app.status) && (
                        <div className="record-row-actions">
                          {app.status === "pending" && (
                            <button
                              type="button"
                              className="btn-secondary"
                              disabled={busyActionId === app.id}
                              onClick={() => handleTransitionApplication(req.id, app.id, "shortlisted")}
                            >
                              Shortlist
                            </button>
                          )}
                          <button
                            type="button"
                            className="btn-primary"
                            disabled={busyActionId === app.id}
                            onClick={() => handleTransitionApplication(req.id, app.id, "accepted")}
                          >
                            {busyActionId === app.id ? "Booking..." : "Accept & Assign Helper"}
                          </button>
                          <button
                            type="button"
                            className="btn-secondary"
                            disabled={busyActionId === app.id}
                            onClick={() => handleTransitionApplication(req.id, app.id, "rejected")}
                          >
                            Reject
                          </button>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </article>
        ))
      )}
    </div>
  );
}
