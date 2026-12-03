import StatusBadge from "./StatusBadge";

export default function Sidebar({
  roleTitle,
  userName,
  userSubtitle = "",
  items = [],
  activeKey,
  onSelect,
  onLogout,
}) {
  return (
    <aside className="dashboard-sidebar" aria-label={`${roleTitle} navigation`}>
      <div className="sidebar-profile-box">
        <StatusBadge tone="primary">{roleTitle}</StatusBadge>
        <strong className="sidebar-user-name">{userName}</strong>
        {userSubtitle && <span className="sidebar-user-sub">{userSubtitle}</span>}
      </div>

      <nav className="sidebar-nav">
        {items.map((item) => {
          const isActive = item.key === activeKey;
          return (
            <button
              key={item.key}
              type="button"
              className={`sidebar-nav-btn ${isActive ? "is-active" : ""}`}
              onClick={() => onSelect(item.key)}
            >
              <span>{item.label}</span>
              {typeof item.badge === "number" && item.badge > 0 && (
                <span className="sidebar-count-pill">{item.badge}</span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="sidebar-footer">
        <button type="button" className="sidebar-logout-btn" onClick={onLogout}>
          Logout
        </button>
      </div>
    </aside>
  );
}
