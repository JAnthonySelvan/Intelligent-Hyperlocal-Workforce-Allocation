import { useCallback, useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import EmptyState from "../components/EmptyState";
import ErrorMessage from "../components/ErrorMessage";
import LoadingSkeleton from "../components/LoadingSkeleton";
import ServiceCategoryCard from "../components/ServiceCategoryCard";
import StatusBadge from "../components/StatusBadge";
import { fetchServiceCategories, formatCategoryApiError } from "../services/serviceCategoryApi";

const HOW_IT_WORKS_STEPS = [
  {
    step: "01",
    title: "Describe your service requirement.",
    description:
      "Enter your home repair or maintenance issue in natural language along with urgency, expected duration, schedule, and location.",
  },
  {
    step: "02",
    title: "Get matched with nearby professionals.",
    description:
      "Model 1 classifies your request, validates scope, persists eligible requests in MongoDB, and filters verified nearby workers with open workload capacity.",
  },
  {
    step: "03",
    title: "Select a suitable professional.",
    description:
      "Review candidate trade skills, years of experience, coarse area, geospatial distance, capacity, and genuine ratings with privacy protection.",
  },
  {
    step: "04",
    title: "Track your service booking.",
    description:
      "Upcoming booking and role authentication milestones connect provider acceptance, active job tracking, and post-completion feedback.",
  },
];

const WHY_CHOOSE_FEATURES = [
  {
    title: "Location-aware discovery",
    description:
      "Geospatial 2dsphere queries filter workers within your chosen search radius and each professional's stated service radius.",
  },
  {
    title: "Skill compatibility",
    description:
      "Natural-language requests map through a strict canonical taxonomy isolating skilled service providers from helper workflows.",
  },
  {
    title: "Availability-aware filtering",
    description:
      "Only active, verified, currently available professionals appear in customer discovery searches.",
  },
  {
    title: "Workload-aware eligibility",
    description:
      "Candidates with active workloads at or above maximum capacity are excluded so open job slots remain accurate.",
  },
  {
    title: "Transparent recommendation explanations",
    description:
      "Candidate results clearly disclose deterministic database eligibility and distance sorting without fabricated ML ranking scores.",
  },
];

function MarketplaceHeroIllustration() {
  return (
    <div className="hero-visual-panel" aria-label="Platform workflow summary">
      <div className="hero-visual-header">
        <span className="hero-visual-title">Live Request Pipeline</span>
        <StatusBadge tone="success">Model 1 Active</StatusBadge>
      </div>

      <svg
        className="hero-diagram-svg"
        viewBox="0 0 380 170"
        fill="none"
        role="img"
        aria-label="Customer request flows from React UI through FastAPI and Model 1 to nearby provider discovery"
      >
        <rect x="10" y="18" width="104" height="58" rx="10" fill="#F5F7FA" stroke="#D0D8E4" />
        <text x="62" y="42" textAnchor="middle" fill="#14213D" fontSize="11" fontWeight="700">
          Customer Request
        </text>
        <text x="62" y="59" textAnchor="middle" fill="#667085" fontSize="9.5">
          Geo + Description
        </text>

        <path d="M118 47H138" stroke="#0F8B8D" strokeWidth="2.2" strokeLinecap="round" />
        <polygon points="136,42 145,47 136,52" fill="#0F8B8D" />

        <rect x="148" y="18" width="102" height="58" rx="10" fill="#14213D" />
        <text x="199" y="42" textAnchor="middle" fill="#FFFFFF" fontSize="11" fontWeight="700">
          ML Classification
        </text>
        <text x="199" y="59" textAnchor="middle" fill="#F4A261" fontSize="9.5">
          FastAPI + Model 1
        </text>

        <path d="M254 47H274" stroke="#0F8B8D" strokeWidth="2.2" strokeLinecap="round" />
        <polygon points="272,42 281,47 272,52" fill="#0F8B8D" />

        <rect x="284" y="18" width="86" height="58" rx="10" fill="#E6F4F4" stroke="#0F8B8D" />
        <text x="327" y="42" textAnchor="middle" fill="#0B5F61" fontSize="11" fontWeight="700">
          MongoDB Atlas
        </text>
        <text x="327" y="59" textAnchor="middle" fill="#182230" fontSize="9.5">
          Persist &amp; Filter
        </text>

        <rect x="10" y="98" width="360" height="56" rx="10" fill="#FFFFFF" stroke="#DCE3EE" />
        <circle cx="34" cy="126" r="10" fill="#E8F5EF" />
        <path
          d="M29.5 126L32.8 129.2L39 123"
          stroke="#16865B"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <text x="54" y="121" fill="#182230" fontSize="11" fontWeight="700">
          Nearby Provider Discovery
        </text>
        <text x="54" y="138" fill="#667085" fontSize="9.5">
          Filtered by trade, verification, availability, workload &amp; distance
        </text>
      </svg>

      <div className="hero-workflow-list">
        <div className="hero-workflow-item">
          <span>Customer &rarr; Service Provider</span>
          <StatusBadge tone="success">Discovery Live</StatusBadge>
        </div>
        <div className="hero-workflow-item">
          <span>Customer &rarr; Helper</span>
          <StatusBadge tone="warning">Planned Workflow</StatusBadge>
        </div>
        <div className="hero-workflow-item">
          <span>Provider &rarr; Helper</span>
          <StatusBadge tone="warning">Planned Workflow</StatusBadge>
        </div>
      </div>
    </div>
  );
}

export default function LandingPage() {
  const location = useLocation();
  const [categories, setCategories] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");

  const loadCategories = useCallback(async () => {
    setIsLoading(true);
    setError("");
    try {
      const data = await fetchServiceCategories({
        workerType: "service_provider",
        workflowType: "customer_to_provider",
      });
      setCategories(Array.isArray(data?.categories) ? data.categories : []);
    } catch (err) {
      setCategories([]);
      setError(formatCategoryApiError(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadCategories();
  }, [loadCategories]);

  useEffect(() => {
    if (location.hash === "#how-it-works") {
      const el = document.getElementById("how-it-works");
      el?.scrollIntoView({ behavior: "smooth" });
    }
  }, [location.hash]);

  return (
    <div className="landing-page">
      <section className="hero-section">
        <div className="container-wide hero-grid">
          <div className="hero-copy-col">
            <StatusBadge tone="primary" className="hero-eyebrow-badge">
              Hyperlocal Service Marketplace
            </StatusBadge>
            <h1 className="hero-headline">Find Trusted Professionals Near You</h1>
            <p className="hero-supporting-text">
              Connect with skilled service providers and reliable helpers for your everyday needs.
            </p>
            <div className="hero-cta-row">
              <Link to="/services" className="btn-primary btn-lg">
                Find a Professional
              </Link>
              <Link to="/become-professional" className="btn-outline-navy btn-lg">
                Join as a Professional
              </Link>
            </div>
            <p className="hero-trust-note">
              Powered by FastAPI, MongoDB Atlas geospatial indexing, and live Model 1 request
              classification.
            </p>
          </div>

          <div className="hero-visual-col">
            <MarketplaceHeroIllustration />
          </div>
        </div>
      </section>

      <section id="services" className="landing-section">
        <div className="container-wide">
          <div className="section-header-row">
            <div>
              <p className="eyebrow">Canonical Catalog</p>
              <h2 className="section-heading">Explore Service Categories</h2>
              <p className="section-subtitle">
                Active skilled trade categories loaded directly from the marketplace catalog in
                MongoDB Atlas.
              </p>
            </div>
            <Link to="/services" className="btn-secondary">
              Open Service Request Form
            </Link>
          </div>

          {isLoading && (
            <LoadingSkeleton count={6} label="Loading active service categories..." />
          )}

          {!isLoading && error && (
            <ErrorMessage
              title="Service Catalog Unavailable"
              message={error}
              onRetry={loadCategories}
            />
          )}

          {!isLoading && !error && categories.length === 0 && (
            <EmptyState
              title="No Active Categories Found"
              message="No active customer-to-provider service categories are currently returned by the catalog API."
              action={
                <Link to="/services" className="btn-primary">
                  Go to Service Request
                </Link>
              }
            />
          )}

          {!isLoading && !error && categories.length > 0 && (
            <div className="categories-grid">
              {categories.map((category) => (
                <ServiceCategoryCard key={category.id || category.canonical_key} category={category} />
              ))}
            </div>
          )}
        </div>
      </section>

      <section id="how-it-works" className="landing-section landing-section-alt">
        <div className="container-wide">
          <div className="section-header-center">
            <p className="eyebrow">Workflow Overview</p>
            <h2 className="section-heading">How It Works</h2>
            <p className="section-subtitle">
              From natural-language issue description to transparent local matching in four clear
              steps.
            </p>
          </div>

          <div className="steps-grid">
            {HOW_IT_WORKS_STEPS.map((item) => (
              <article key={item.step} className="step-card">
                <span className="step-number">{item.step}</span>
                <h3 className="step-card-title">{item.title}</h3>
                <p className="step-card-desc">{item.description}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="landing-section">
        <div className="container-wide">
          <div className="section-header-center">
            <p className="eyebrow">Platform Capabilities</p>
            <h2 className="section-heading">Why Choose Us</h2>
            <p className="section-subtitle">
              Built around deterministic eligibility gates, geospatial constraints, and honest AI
              integration.
            </p>
          </div>

          <div className="features-grid">
            {WHY_CHOOSE_FEATURES.map((feature) => (
              <article key={feature.title} className="feature-card">
                <h3 className="feature-card-title">{feature.title}</h3>
                <p className="feature-card-desc">{feature.description}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section id="become-professional" className="landing-section landing-section-alt">
        <div className="container-wide">
          <div className="pro-cta-card">
            <div className="pro-cta-grid">
              <div className="pro-cta-copy">
                <p className="eyebrow">For Service Providers &amp; Helpers</p>
                <h2 className="section-heading">Become a Professional</h2>
                <p className="pro-cta-lead">
                  Join the hyperlocal workforce platform to receive nearby customer requests aligned
                  with your verified skills, preferred service radius, and active job capacity.
                </p>
                <div className="pro-cta-actions">
                  <Link to="/register" className="btn-primary btn-lg">
                    Register as a Professional
                  </Link>
                  <Link to="/become-professional" className="btn-outline-navy btn-lg">
                    View Onboarding Details
                  </Link>
                </div>
              </div>

              <div className="pro-benefits-panel">
                <div className="pro-benefit-item">
                  <strong>1. Define canonical skills &amp; trade focus</strong>
                  <span>
                    Configure skilled provider categories or helper tasks without mixing workflow
                    scopes.
                  </span>
                </div>
                <div className="pro-benefit-item">
                  <strong>2. Control service radius &amp; availability</strong>
                  <span>
                    Match strictly with nearby requests inside your geographic coverage area when
                    you are available.
                  </span>
                </div>
                <div className="pro-benefit-item">
                  <strong>3. Protect workload capacity &amp; verification</strong>
                  <span>
                    Verified badge controls and active workload limits roll out cleanly with real
                    role authentication in Milestone 2.
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
