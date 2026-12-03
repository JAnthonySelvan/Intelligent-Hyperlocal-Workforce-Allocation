import { Link } from "react-router-dom";
import PageHeader from "../components/PageHeader";
import StatusBadge from "../components/StatusBadge";

const MODE_CONTENT = {
  login: {
    eyebrow: "Authentication (Milestone 2)",
    title: "Account Sign In",
    subtitle:
      "JWT + Argon2id user login across Customer, Service Provider, Helper, and Admin accounts.",
    statusText: "Milestone 2 Pending",
    description:
      "Authentication endpoints are scheduled next in Milestone 2 using the existing Argon2id security foundation and backend UserRepository. Dummy logins and browser-supplied identity bypasses are intentionally disabled.",
  },
  register: {
    eyebrow: "Onboarding (Milestone 2)",
    title: "Create Your Marketplace Account",
    subtitle:
      "Self-registration supports Customer, Service Provider, and Helper roles backed by MongoDB.",
    statusText: "Milestone 2 Pending",
    description:
      "Real database user registration and role-specific profile creation are queued in Milestone 2. Admin accounts cannot be publicly self-registered.",
  },
  "become-professional": {
    eyebrow: "Service Providers & Helpers",
    title: "Become a Verified Professional",
    subtitle:
      "Offer skilled trade services or helper support with location-radius and workload controls.",
    statusText: "Onboarding Scheduled",
    description:
      "Provider and Helper registration, profile management, and incoming job acceptance require real backend authentication (Milestone 2) and dashboard endpoints (Milestones 3 and 5).",
  },
};

export default function AuthPendingPage({ mode = "login" }) {
  const copy = MODE_CONTENT[mode] || MODE_CONTENT.login;

  return (
    <div className="content-container">
      <PageHeader
        eyebrow={copy.eyebrow}
        title={copy.title}
        subtitle={copy.subtitle}
        action={<StatusBadge tone="warning">{copy.statusText}</StatusBadge>}
      />

      <section className="card pending-auth-card">
        <h2>Backend Authentication Required Next</h2>
        <p>{copy.description}</p>
        <p className="pending-auth-note">
          Meanwhile, the live Customer Request, Model 1 Classification, MongoDB Persistence, and
          Provider Discovery workflow is operational and ready to test.
        </p>

        <div className="pending-auth-actions">
          <Link to="/services" className="btn-primary">
            Explore Customer Request &amp; Discovery
          </Link>
          <Link to="/" className="btn-outline-navy">
            Back to Home
          </Link>
        </div>
      </section>
    </div>
  );
}
