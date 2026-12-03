import { useState } from "react";
import { Link, NavLink } from "react-router-dom";

function BrandMarkIcon() {
  return (
    <svg
      className="brand-mark-svg"
      width="28"
      height="28"
      viewBox="0 0 28 28"
      fill="none"
      aria-hidden="true"
    >
      <rect width="28" height="28" rx="8" fill="#14213D" />
      <path
        d="M8 14.5L12.2 10.3L15.8 13.9L20 9.7"
        stroke="#F4A261"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="20" cy="9.7" r="2.2" fill="#0F8B8D" />
      <path
        d="M8 19.5H20"
        stroke="#FFFFFF"
        strokeWidth="2"
        strokeLinecap="round"
        strokeOpacity="0.85"
      />
    </svg>
  );
}

export default function Navbar() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const closeMenu = () => setMobileMenuOpen(false);

  return (
    <header className="site-navbar">
      <div className="navbar-inner">
        <Link to="/" className="navbar-brand" onClick={closeMenu}>
          <BrandMarkIcon />
          <div className="navbar-brand-text">
            <span className="brand-title">Hyperlocal Workforce</span>
            <span className="brand-subtitle">Service Allocation Platform</span>
          </div>
        </Link>

        <button
          type="button"
          className="nav-mobile-toggle"
          aria-expanded={mobileMenuOpen}
          aria-label="Toggle navigation menu"
          onClick={() => setMobileMenuOpen((prev) => !prev)}
        >
          <span className="hamburger-bar" />
          <span className="hamburger-bar" />
          <span className="hamburger-bar" />
        </button>

        <nav
          className={`navbar-links ${mobileMenuOpen ? "is-open" : ""}`}
          aria-label="Primary navigation"
        >
          <div className="nav-group-primary">
            <NavLink
              to="/"
              end
              className={({ isActive }) => `nav-link ${isActive ? "is-active" : ""}`}
              onClick={closeMenu}
            >
              Home
            </NavLink>
            <NavLink
              to="/services"
              className={({ isActive }) => `nav-link ${isActive ? "is-active" : ""}`}
              onClick={closeMenu}
            >
              Explore Services
            </NavLink>
            <Link to="/#how-it-works" className="nav-link" onClick={closeMenu}>
              How It Works
            </Link>
            <NavLink
              to="/become-professional"
              className={({ isActive }) => `nav-link ${isActive ? "is-active" : ""}`}
              onClick={closeMenu}
            >
              Become a Professional
            </NavLink>
          </div>

          <div className="nav-group-actions">
            <NavLink
              to="/login"
              className={({ isActive }) => `nav-btn-ghost ${isActive ? "is-active" : ""}`}
              onClick={closeMenu}
            >
              Login
            </NavLink>
            <Link to="/register" className="nav-btn-cta" onClick={closeMenu}>
              Get Started
            </Link>
          </div>
        </nav>
      </div>
    </header>
  );
}
