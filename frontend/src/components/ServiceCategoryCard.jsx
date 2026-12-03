import { Link } from "react-router-dom";
import StatusBadge from "./StatusBadge";

function CategoryIcon({ canonicalKey }) {
  switch (canonicalKey) {
    case "electrician":
      return (
        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" aria-hidden="true">
          <path
            d="M13 2L4 14H11L10 22L20 10H13L13 2Z"
            stroke="currentColor"
            strokeWidth="1.9"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );
    case "plumber":
      return (
        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" aria-hidden="true">
          <path
            d="M12 3C9.2 7.2 6.5 10.6 6.5 14A5.5 5.5 0 0 0 17.5 14C17.5 10.6 14.8 7.2 12 3Z"
            stroke="currentColor"
            strokeWidth="1.9"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );
    case "carpenter":
      return (
        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" aria-hidden="true">
          <path
            d="M14.7 6.3A4 4 0 0 0 9.3 11.7L4 17V20H7L12.3 14.7A4 4 0 0 0 17.7 9.3L15.4 11.6L12.4 8.6L14.7 6.3Z"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );
    case "painter":
      return (
        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" aria-hidden="true">
          <rect
            x="4"
            y="4"
            width="13"
            height="6"
            rx="1.5"
            stroke="currentColor"
            strokeWidth="1.9"
          />
          <path
            d="M17 7H19.5V12.5L12 14.5V20"
            stroke="currentColor"
            strokeWidth="1.9"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );
    case "ac_technician":
      return (
        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" aria-hidden="true">
          <path
            d="M12 3V21M3 12H21M5.6 5.6L18.4 18.4M18.4 5.6L5.6 18.4"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
          />
        </svg>
      );
    case "cleaning_service":
      return (
        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" aria-hidden="true">
          <path
            d="M12 3L13.8 8.2L19 10L13.8 11.8L12 17L10.2 11.8L5 10L10.2 8.2L12 3Z"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );
    default:
      return (
        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" aria-hidden="true">
          <rect x="4" y="4" width="7" height="7" rx="1.5" stroke="currentColor" strokeWidth="1.8" />
          <rect x="13" y="4" width="7" height="7" rx="1.5" stroke="currentColor" strokeWidth="1.8" />
          <rect x="4" y="13" width="7" height="7" rx="1.5" stroke="currentColor" strokeWidth="1.8" />
          <rect x="13" y="13" width="7" height="7" rx="1.5" stroke="currentColor" strokeWidth="1.8" />
        </svg>
      );
  }
}

export default function ServiceCategoryCard({ category }) {
  const workflowLabel =
    category.worker_type === "service_provider" ? "Skilled Trade" : "Helper Workflow";

  return (
    <article className="category-card" data-testid="service-category-card">
      <div className="category-card-top">
        <div className="category-icon-box">
          <CategoryIcon canonicalKey={category.canonical_key} />
        </div>
        <StatusBadge tone={category.worker_type === "service_provider" ? "secondary" : "primary"}>
          {workflowLabel}
        </StatusBadge>
      </div>

      <h3 className="category-card-title">{category.display_name}</h3>
      <p className="category-card-desc">{category.description}</p>

      <div className="category-card-footer">
        <span className="category-key-tag">{category.canonical_key}</span>
        <Link
          to={`/services?category=${encodeURIComponent(category.canonical_key)}`}
          className="category-action-link"
        >
          Find {category.display_name} &rarr;
        </Link>
      </div>
    </article>
  );
}
