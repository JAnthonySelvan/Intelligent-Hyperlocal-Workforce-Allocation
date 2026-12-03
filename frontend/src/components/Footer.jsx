import { Link } from "react-router-dom";

export default function Footer() {
  return (
    <footer className="site-footer">
      <div className="footer-inner">
        <div className="footer-brand-col">
          <h2 className="footer-brand-heading">Hyperlocal Workforce Allocation</h2>
          <p className="footer-copy">
            Intelligent service request classification and hyperlocal workforce matching platform
            connecting customers, verified service providers, and helpers.
          </p>
        </div>

        <div className="footer-col">
          <h3 className="footer-heading">Marketplace</h3>
          <ul className="footer-links">
            <li>
              <Link to="/">Home</Link>
            </li>
            <li>
              <Link to="/services">Explore Services</Link>
            </li>
            <li>
              <Link to="/#how-it-works">How It Works</Link>
            </li>
            <li>
              <Link to="/become-professional">Become a Professional</Link>
            </li>
          </ul>
        </div>

        <div className="footer-col">
          <h3 className="footer-heading">Platform Access</h3>
          <ul className="footer-links">
            <li>
              <Link to="/login">Account Login</Link>
            </li>
            <li>
              <Link to="/register">Create Account</Link>
            </li>
            <li>
              <Link to="/services">Customer Request Flow</Link>
            </li>
          </ul>
        </div>

        <div className="footer-col">
          <h3 className="footer-heading">Architecture Transparency</h3>
          <p className="footer-copy">
            Built with React, FastAPI, MongoDB Atlas, and a dedicated ML inference service.
            Provider discovery currently applies deterministic geo, verification, availability, and
            workload eligibility filters.
          </p>
        </div>
      </div>

      <div className="footer-bottom">
        <span>Intelligent Hyperlocal Workforce Allocation &amp; Service Recommendation System</span>
        <span>Final Year Engineering Project</span>
      </div>
    </footer>
  );
}
