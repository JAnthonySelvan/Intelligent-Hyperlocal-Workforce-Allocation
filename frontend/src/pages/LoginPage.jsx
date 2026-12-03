import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import PageHeader from "../components/PageHeader";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { formatAuthApiError, getDashboardPathForRole } from "../services/authApi";

export default function LoginPage() {
  const { isAuthenticated, isAuthLoading, user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [apiError, setApiError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  if (!isAuthLoading && isAuthenticated && user) {
    return <Navigate to={getDashboardPathForRole(user.role)} replace />;
  }

  const handleSubmit = async (event) => {
    event.preventDefault();
    const errors = {};
    const trimmedEmail = email.trim().toLowerCase();
    if (!trimmedEmail || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(trimmedEmail)) {
      errors.email = "Please enter a valid email address.";
    }
    if (!password || !password.trim()) {
      errors.password = "Password is required.";
    }
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    setFieldErrors({});
    setApiError("");
    setIsSubmitting(true);
    try {
      const session = await login({ email: trimmedEmail, password });
      const roleTarget = getDashboardPathForRole(session?.user?.role);
      const fromPath = location.state?.from;
      const target =
        typeof fromPath === "string" && fromPath.startsWith(`/${session?.user?.role}`)
          ? fromPath
          : roleTarget;
      navigate(target, { replace: true });
    } catch (err) {
      setApiError(formatAuthApiError(err));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="content-container auth-page-container">
      <PageHeader
        eyebrow="Account Access"
        title="Sign In to Hyperlocal Workforce"
        subtitle="Authenticate securely with your registered Customer, Service Provider, Helper, or Admin account."
        action={<StatusBadge tone="secondary">Argon2id + HttpOnly JWT</StatusBadge>}
      />

      <form className="card auth-card" onSubmit={handleSubmit} noValidate>
        <div className="field-group">
          <label className="field-label required" htmlFor="loginEmail">
            Email Address
          </label>
          <input
            id="loginEmail"
            name="email"
            type="email"
            autoComplete="email"
            className={`input-control ${fieldErrors.email ? "has-error" : ""}`}
            placeholder="you@example.com"
            value={email}
            onChange={(e) => {
              setEmail(e.target.value);
              if (fieldErrors.email) setFieldErrors((prev) => ({ ...prev, email: "" }));
            }}
            disabled={isSubmitting}
            required
          />
          {fieldErrors.email && <p className="field-error">{fieldErrors.email}</p>}
        </div>

        <div className="field-group">
          <label className="field-label required" htmlFor="loginPassword">
            Password
          </label>
          <div className="password-input-wrap">
            <input
              id="loginPassword"
              name="password"
              type={showPassword ? "text" : "password"}
              autoComplete="current-password"
              className={`input-control ${fieldErrors.password ? "has-error" : ""}`}
              placeholder="Enter your password"
              value={password}
              onChange={(e) => {
                setPassword(e.target.value);
                if (fieldErrors.password) setFieldErrors((prev) => ({ ...prev, password: "" }));
              }}
              disabled={isSubmitting}
              required
            />
            <button
              type="button"
              className="btn-secondary password-toggle-btn"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? "Hide password" : "Show password"}
            >
              {showPassword ? "Hide" : "Show"}
            </button>
          </div>
          {fieldErrors.password && <p className="field-error">{fieldErrors.password}</p>}
        </div>

        {apiError && (
          <div className="alert alert-error" role="alert">
            <strong>Sign in failed:</strong> {apiError}
          </div>
        )}

        <div className="auth-submit-row">
          <button type="submit" className="btn-primary btn-lg" disabled={isSubmitting}>
            {isSubmitting ? "Signing In..." : "Sign In"}
          </button>
          <p className="auth-switch-text">
            New to the platform?{" "}
            <Link to="/register" className="category-action-link">
              Create an account
            </Link>
          </p>
        </div>
      </form>
    </div>
  );
}
