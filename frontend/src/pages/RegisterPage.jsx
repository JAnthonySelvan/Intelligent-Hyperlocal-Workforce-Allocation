import { useEffect, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import PageHeader from "../components/PageHeader";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { formatAuthApiError, getDashboardPathForRole } from "../services/authApi";
import { fetchServiceCategories } from "../services/serviceCategoryApi";

const HELPER_SKILL_OPTIONS = [
  { key: "cleaning_assistance", label: "Cleaning Assistance" },
  { key: "loading_and_unloading", label: "Loading and Unloading" },
  { key: "general_labour", label: "General Labour" },
  { key: "furniture_moving", label: "Furniture Moving" },
  { key: "gardening", label: "Gardening" },
  { key: "construction_assistance", label: "Construction Assistance" },
  { key: "painting_assistance", label: "Painting Assistance" },
  { key: "electrical_assistance", label: "Electrical Assistance" },
  { key: "plumbing_assistance", label: "Plumbing Assistance" },
  { key: "event_setup", label: "Event Setup" },
  { key: "packing_assistance", label: "Packing Assistance" },
];

export default function RegisterPage({ defaultRole = "customer" }) {
  const { isAuthenticated, isAuthLoading, user, register } = useAuth();
  const navigate = useNavigate();

  const [role, setRole] = useState(
    ["customer", "provider", "helper"].includes(defaultRole) ? defaultRole : "customer"
  );
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [phone, setPhone] = useState("");

  // Shared worker/customer location fields (never defaulted with fake coords)
  const [city, setCity] = useState("");
  const [locality, setLocality] = useState("");
  const [postalCode, setPostalCode] = useState("");
  const [locationZone, setLocationZone] = useState("Urban");
  const [latitude, setLatitude] = useState("");
  const [longitude, setLongitude] = useState("");
  const [geoStatus, setGeoStatus] = useState("");

  // Provider-specific fields
  const [serviceCategories, setServiceCategories] = useState([]);
  const [primaryCategoryKey, setPrimaryCategoryKey] = useState("");
  const [skillsText, setSkillsText] = useState("");
  const [bio, setBio] = useState("");
  const [experienceYears, setExperienceYears] = useState("");
  const [serviceRadiusKm, setServiceRadiusKm] = useState("15");
  const [maxActiveWorkload, setMaxActiveWorkload] = useState("3");

  // Helper-specific fields
  const [selectedHelperSkills, setSelectedHelperSkills] = useState([]);
  const [helperWorkflows, setHelperWorkflows] = useState([
    "customer_to_helper",
    "provider_to_helper",
  ]);

  const [fieldErrors, setFieldErrors] = useState({});
  const [apiError, setApiError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    setRole(["customer", "provider", "helper"].includes(defaultRole) ? defaultRole : "customer");
  }, [defaultRole]);

  useEffect(() => {
    let active = true;
    fetchServiceCategories({ workerType: "service_provider" })
      .then((res) => {
        if (active && Array.isArray(res?.categories)) {
          setServiceCategories(res.categories);
          if (!primaryCategoryKey && res.categories.length > 0) {
            setPrimaryCategoryKey(res.categories[0].canonical_key);
          }
        }
      })
      .catch(() => {
        if (active) setServiceCategories([]);
      });
    return () => {
      active = false;
    };
  }, [primaryCategoryKey]);

  if (!isAuthLoading && isAuthenticated && user) {
    return <Navigate to={getDashboardPathForRole(user.role)} replace />;
  }

  const handleUseCurrentLocation = () => {
    if (!navigator.geolocation) {
      setGeoStatus("Geolocation unavailable in this browser. Enter coordinates manually.");
      return;
    }
    setGeoStatus("Reading current GPS coordinates...");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLatitude(pos.coords.latitude.toFixed(6));
        setLongitude(pos.coords.longitude.toFixed(6));
        setGeoStatus("Coordinates captured from browser.");
      },
      () => {
        setGeoStatus("Permission denied or unavailable. Enter coordinates manually.");
      },
      { enableHighAccuracy: false, timeout: 8000 }
    );
  };

  const toggleHelperSkill = (skillKey) => {
    setSelectedHelperSkills((prev) =>
      prev.includes(skillKey) ? prev.filter((item) => item !== skillKey) : [...prev, skillKey]
    );
  };

  const toggleHelperWorkflow = (wf) => {
    setHelperWorkflows((prev) =>
      prev.includes(wf) ? prev.filter((item) => item !== wf) : [...prev, wf]
    );
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const errors = {};
    const cleanedName = fullName.trim().replace(/\s+/g, " ");
    const cleanedEmail = email.trim().toLowerCase();

    if (cleanedName.length < 2) {
      errors.fullName = "Full name must be at least 2 characters.";
    }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(cleanedEmail)) {
      errors.email = "Enter a valid email address.";
    }
    if (
      password.length < 8 ||
      !/[A-Za-z]/.test(password) ||
      !/\d/.test(password) ||
      password !== password.trim()
    ) {
      errors.password =
        "Password must be at least 8 characters with letters, numbers, and no outer spaces.";
    }

    const latNum = Number(latitude);
    const lonNum = Number(longitude);
    const hasCoords = latitude.trim() !== "" || longitude.trim() !== "";
    const coordsValid =
      latitude.trim() !== "" &&
      longitude.trim() !== "" &&
      Number.isFinite(latNum) &&
      Number.isFinite(lonNum) &&
      latNum >= -90 &&
      latNum <= 90 &&
      lonNum >= -180 &&
      lonNum <= 180;

    if (role === "customer") {
      if (hasCoords && !coordsValid) {
        errors.location = "Enter both valid latitude (-90..90) and longitude (-180..180).";
      }
    } else {
      if (!city.trim()) errors.city = "City is required for worker profiles.";
      if (!coordsValid) {
        errors.location = "Valid latitude and longitude coordinates are required.";
      }
      const expNum = Number(experienceYears);
      if (
        experienceYears.trim() === "" ||
        !Number.isFinite(expNum) ||
        expNum < 0 ||
        expNum > 50
      ) {
        errors.experienceYears = "Experience years must be between 0 and 50.";
      }
      const radNum = Number(serviceRadiusKm);
      if (!Number.isFinite(radNum) || radNum < 1 || radNum > 100) {
        errors.serviceRadiusKm = "Service radius must be between 1 and 100 km.";
      }
    }

    if (role === "provider") {
      if (!primaryCategoryKey) errors.primaryCategoryKey = "Select a primary service category.";
      const parsedSkills = skillsText
        .split(",")
        .map((s) => s.trim())
        .filter((s) => s.length >= 2);
      if (parsedSkills.length === 0) {
        errors.skillsText = "Enter at least one comma-separated skill (2+ chars each).";
      }
    }

    if (role === "helper") {
      if (selectedHelperSkills.length === 0) {
        errors.helperSkills = "Select at least one canonical helper skill.";
      }
      if (helperWorkflows.length === 0) {
        errors.helperWorkflows = "Select at least one preferred workflow.";
      }
    }

    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    setFieldErrors({});
    setApiError("");
    setIsSubmitting(true);

    const payload = {
      role,
      full_name: cleanedName,
      email: cleanedEmail,
      password,
      phone: phone.trim() ? phone.trim() : null,
      ...(coordsValid
        ? {
            default_location: {
              type: "Point",
              coordinates: [lonNum, latNum],
              city: city.trim() || null,
              locality: locality.trim() || null,
              postal_code: postalCode.trim() || null,
            },
          }
        : {}),
    };

    if (role === "provider") {
      const skills = skillsText
        .split(",")
        .map((s) => s.trim())
        .filter((s) => s.length >= 2);
      payload.provider_profile = {
        primary_category_key: primaryCategoryKey,
        category_keys: [primaryCategoryKey],
        skills,
        bio: bio.trim() || null,
        experience_years: Number(experienceYears),
        location: { type: "Point", coordinates: [lonNum, latNum] },
        city: city.trim(),
        locality: locality.trim() || null,
        location_zone: locationZone,
        service_radius_km: Number(serviceRadiusKm),
        is_available: true,
        max_active_workload: Number(maxActiveWorkload) || 3,
      };
    }

    if (role === "helper") {
      payload.helper_profile = {
        skill_keys: selectedHelperSkills,
        preferred_workflows: helperWorkflows,
        experience_years: Number(experienceYears),
        location: { type: "Point", coordinates: [lonNum, latNum] },
        city: city.trim(),
        locality: locality.trim() || null,
        location_zone: locationZone,
        service_radius_km: Number(serviceRadiusKm),
        is_available: true,
      };
    }

    try {
      const session = await register(payload);
      navigate(getDashboardPathForRole(session?.user?.role), { replace: true });
    } catch (err) {
      setApiError(formatAuthApiError(err));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="content-container">
      <PageHeader
        eyebrow="Create Account"
        title={
          defaultRole === "provider"
            ? "Become a Registered Service Professional"
            : "Join Hyperlocal Workforce"
        }
        subtitle="Create a Customer, Service Provider, or Helper account backed cleanly by MongoDB Atlas and Argon2id hashing. Admin accounts cannot be self-registered."
        action={<StatusBadge tone="primary">Public Registration</StatusBadge>}
      />

      <form className="card form-card" onSubmit={handleSubmit} noValidate>
        <div className="field-group">
          <span className="field-label required">Select Account Role</span>
          <div className="role-selector-grid">
            {[
              {
                key: "customer",
                title: "Customer",
                desc: "Submit service requests, discover workers, and manage bookings.",
              },
              {
                key: "provider",
                title: "Service Provider",
                desc: "Offer skilled trades such as Electrician, Plumber, or AC Technician.",
              },
              {
                key: "helper",
                title: "Helper",
                desc: "Take general labour, loading, packing, or assistance tasks.",
              },
            ].map((option) => (
              <button
                key={option.key}
                type="button"
                className={`role-option-card ${role === option.key ? "is-selected" : ""}`}
                onClick={() => setRole(option.key)}
                disabled={isSubmitting}
              >
                <strong>{option.title}</strong>
                <span>{option.desc}</span>
              </button>
            ))}
          </div>
        </div>

        <fieldset className="fieldset-group">
          <legend className="fieldset-title">Account Details</legend>
          <div className="grid-two">
            <div className="field-group">
              <label className="field-label required" htmlFor="regFullName">
                Full Name
              </label>
              <input
                id="regFullName"
                type="text"
                className={`input-control ${fieldErrors.fullName ? "has-error" : ""}`}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                disabled={isSubmitting}
                required
              />
              {fieldErrors.fullName && <p className="field-error">{fieldErrors.fullName}</p>}
            </div>

            <div className="field-group">
              <label className="field-label required" htmlFor="regEmail">
                Email Address
              </label>
              <input
                id="regEmail"
                type="email"
                className={`input-control ${fieldErrors.email ? "has-error" : ""}`}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                disabled={isSubmitting}
                required
              />
              {fieldErrors.email && <p className="field-error">{fieldErrors.email}</p>}
            </div>

            <div className="field-group">
              <label className="field-label required" htmlFor="regPassword">
                Password
              </label>
              <div className="password-input-wrap">
                <input
                  id="regPassword"
                  type={showPassword ? "text" : "password"}
                  className={`input-control ${fieldErrors.password ? "has-error" : ""}`}
                  placeholder="Min 8 chars, letters + numbers"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  disabled={isSubmitting}
                  required
                />
                <button
                  type="button"
                  className="btn-secondary password-toggle-btn"
                  onClick={() => setShowPassword((prev) => !prev)}
                >
                  {showPassword ? "Hide" : "Show"}
                </button>
              </div>
              {fieldErrors.password && <p className="field-error">{fieldErrors.password}</p>}
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="regPhone">
                Phone (Optional E.164, e.g. +919800001001)
              </label>
              <input
                id="regPhone"
                type="tel"
                className="input-control"
                placeholder="+9198XXXXXXXX"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                disabled={isSubmitting}
              />
            </div>
          </div>
        </fieldset>

        {role === "provider" && (
          <fieldset className="fieldset-group">
            <legend className="fieldset-title">Service Provider Profile</legend>
            <div className="grid-two">
              <div className="field-group">
                <label className="field-label required" htmlFor="regCategoryKey">
                  Primary Category
                </label>
                <select
                  id="regCategoryKey"
                  className={`input-control ${fieldErrors.primaryCategoryKey ? "has-error" : ""}`}
                  value={primaryCategoryKey}
                  onChange={(e) => setPrimaryCategoryKey(e.target.value)}
                  disabled={isSubmitting}
                  required
                >
                  <option value="">Select service category</option>
                  {serviceCategories.map((cat) => (
                    <option key={cat.canonical_key} value={cat.canonical_key}>
                      {cat.display_name}
                    </option>
                  ))}
                </select>
                {fieldErrors.primaryCategoryKey && (
                  <p className="field-error">{fieldErrors.primaryCategoryKey}</p>
                )}
              </div>

              <div className="field-group">
                <label className="field-label required" htmlFor="regProviderSkills">
                  Skills (comma-separated)
                </label>
                <input
                  id="regProviderSkills"
                  type="text"
                  className={`input-control ${fieldErrors.skillsText ? "has-error" : ""}`}
                  placeholder="e.g., MCB Wiring, Ceiling Fan Repair"
                  value={skillsText}
                  onChange={(e) => setSkillsText(e.target.value)}
                  disabled={isSubmitting}
                  required
                />
                {fieldErrors.skillsText && <p className="field-error">{fieldErrors.skillsText}</p>}
              </div>

              <div className="field-group">
                <label className="field-label required" htmlFor="regExpYears">
                  Experience (years)
                </label>
                <input
                  id="regExpYears"
                  type="number"
                  min="0"
                  max="50"
                  step="0.5"
                  className={`input-control ${fieldErrors.experienceYears ? "has-error" : ""}`}
                  value={experienceYears}
                  onChange={(e) => setExperienceYears(e.target.value)}
                  disabled={isSubmitting}
                  required
                />
                {fieldErrors.experienceYears && (
                  <p className="field-error">{fieldErrors.experienceYears}</p>
                )}
              </div>

              <div className="field-group">
                <label className="field-label required" htmlFor="regRadiusKm">
                  Service Radius (km)
                </label>
                <input
                  id="regRadiusKm"
                  type="number"
                  min="1"
                  max="100"
                  className={`input-control ${fieldErrors.serviceRadiusKm ? "has-error" : ""}`}
                  value={serviceRadiusKm}
                  onChange={(e) => setServiceRadiusKm(e.target.value)}
                  disabled={isSubmitting}
                  required
                />
              </div>

              <div className="field-group">
                <label className="field-label" htmlFor="regMaxWorkload">
                  Max Active Concurrent Jobs
                </label>
                <input
                  id="regMaxWorkload"
                  type="number"
                  min="1"
                  max="50"
                  className="input-control"
                  value={maxActiveWorkload}
                  onChange={(e) => setMaxActiveWorkload(e.target.value)}
                  disabled={isSubmitting}
                />
              </div>
            </div>

            <div className="field-group full-width-top">
              <label className="field-label" htmlFor="regBio">
                Professional Bio (Optional)
              </label>
              <textarea
                id="regBio"
                rows={2}
                className="input-control"
                value={bio}
                onChange={(e) => setBio(e.target.value)}
                disabled={isSubmitting}
              />
            </div>
          </fieldset>
        )}

        {role === "helper" && (
          <fieldset className="fieldset-group">
            <legend className="fieldset-title">Helper Skills &amp; Availability</legend>
            <div className="field-group">
              <span className="field-label required">Select Canonical Helper Skills</span>
              <div className="checkbox-chip-grid">
                {HELPER_SKILL_OPTIONS.map((item) => (
                  <label key={item.key} className="checkbox-chip">
                    <input
                      type="checkbox"
                      checked={selectedHelperSkills.includes(item.key)}
                      onChange={() => toggleHelperSkill(item.key)}
                      disabled={isSubmitting}
                    />
                    <span>{item.label}</span>
                  </label>
                ))}
              </div>
              {fieldErrors.helperSkills && (
                <p className="field-error">{fieldErrors.helperSkills}</p>
              )}
            </div>

            <div className="grid-two full-width-top">
              <div className="field-group">
                <label className="field-label required" htmlFor="regHelperExp">
                  Experience (years)
                </label>
                <input
                  id="regHelperExp"
                  type="number"
                  min="0"
                  max="50"
                  step="0.5"
                  className={`input-control ${fieldErrors.experienceYears ? "has-error" : ""}`}
                  value={experienceYears}
                  onChange={(e) => setExperienceYears(e.target.value)}
                  disabled={isSubmitting}
                  required
                />
              </div>
              <div className="field-group">
                <label className="field-label required" htmlFor="regHelperRad">
                  Service Radius (km)
                </label>
                <input
                  id="regHelperRad"
                  type="number"
                  min="1"
                  max="100"
                  className="input-control"
                  value={serviceRadiusKm}
                  onChange={(e) => setServiceRadiusKm(e.target.value)}
                  disabled={isSubmitting}
                  required
                />
              </div>
            </div>

            <div className="field-group full-width-top">
              <span className="field-label required">Preferred Workflows</span>
              <div className="checkbox-chip-grid">
                {[
                  { key: "customer_to_helper", label: "Customer Direct Tasks" },
                  { key: "provider_to_helper", label: "Assist Service Providers" },
                ].map((wf) => (
                  <label key={wf.key} className="checkbox-chip">
                    <input
                      type="checkbox"
                      checked={helperWorkflows.includes(wf.key)}
                      onChange={() => toggleHelperWorkflow(wf.key)}
                      disabled={isSubmitting}
                    />
                    <span>{wf.label}</span>
                  </label>
                ))}
              </div>
              {fieldErrors.helperWorkflows && (
                <p className="field-error">{fieldErrors.helperWorkflows}</p>
              )}
            </div>
          </fieldset>
        )}

        <fieldset className="fieldset-group">
          <div className="legend-row">
            <legend className="fieldset-title">
              {role === "customer" ? "Default Location (Optional)" : "Service Base Location"}
            </legend>
            <button
              type="button"
              className="btn-secondary"
              onClick={handleUseCurrentLocation}
              disabled={isSubmitting}
            >
              Use My Current Location
            </button>
          </div>
          {geoStatus && <p className="helper-text geo-note">{geoStatus}</p>}
          {fieldErrors.location && <p className="field-error geo-note">{fieldErrors.location}</p>}

          <div className="grid-two">
            <div className="field-group">
              <label
                className={`field-label ${role !== "customer" ? "required" : ""}`}
                htmlFor="regCity"
              >
                City
              </label>
              <input
                id="regCity"
                type="text"
                className={`input-control ${fieldErrors.city ? "has-error" : ""}`}
                value={city}
                onChange={(e) => setCity(e.target.value)}
                disabled={isSubmitting}
              />
              {fieldErrors.city && <p className="field-error">{fieldErrors.city}</p>}
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="regLocality">
                Locality
              </label>
              <input
                id="regLocality"
                type="text"
                className="input-control"
                value={locality}
                onChange={(e) => setLocality(e.target.value)}
                disabled={isSubmitting}
              />
            </div>

            <div className="field-group">
              <label
                className={`field-label ${role !== "customer" ? "required" : ""}`}
                htmlFor="regLat"
              >
                Latitude
              </label>
              <input
                id="regLat"
                type="number"
                step="any"
                className="input-control"
                placeholder="e.g., 13.0102"
                value={latitude}
                onChange={(e) => setLatitude(e.target.value)}
                disabled={isSubmitting}
              />
            </div>

            <div className="field-group">
              <label
                className={`field-label ${role !== "customer" ? "required" : ""}`}
                htmlFor="regLon"
              >
                Longitude
              </label>
              <input
                id="regLon"
                type="number"
                step="any"
                className="input-control"
                placeholder="e.g., 80.2496"
                value={longitude}
                onChange={(e) => setLongitude(e.target.value)}
                disabled={isSubmitting}
              />
            </div>

            {role !== "customer" ? (
              <div className="field-group">
                <label className="field-label required" htmlFor="regZone">
                  Location Zone
                </label>
                <select
                  id="regZone"
                  className="input-control"
                  value={locationZone}
                  onChange={(e) => setLocationZone(e.target.value)}
                  disabled={isSubmitting}
                >
                  <option value="Urban">Urban</option>
                  <option value="Semi-Urban">Semi-Urban</option>
                  <option value="Rural">Rural</option>
                </select>
              </div>
            ) : (
              <div className="field-group">
                <label className="field-label" htmlFor="regPostal">
                  Postal Code
                </label>
                <input
                  id="regPostal"
                  type="text"
                  className="input-control"
                  value={postalCode}
                  onChange={(e) => setPostalCode(e.target.value)}
                  disabled={isSubmitting}
                />
              </div>
            )}
          </div>
        </fieldset>

        {apiError && (
          <div className="alert alert-error" role="alert">
            <strong>Registration failed:</strong> {apiError}
          </div>
        )}

        <div className="auth-submit-row">
          <button type="submit" className="btn-primary btn-lg" disabled={isSubmitting}>
            {isSubmitting ? "Creating Account..." : "Create Account"}
          </button>
          <p className="auth-switch-text">
            Already registered?{" "}
            <Link to="/login" className="category-action-link">
              Sign In
            </Link>
          </p>
        </div>
      </form>
    </div>
  );
}
