export default function PageHeader({ eyebrow = "", title, subtitle = "", action = null }) {
  return (
    <div className="ui-page-header">
      <div className="ui-page-header-text">
        {eyebrow && <p className="eyebrow">{eyebrow}</p>}
        <h1 className="page-heading">{title}</h1>
        {subtitle && <p className="page-subtitle">{subtitle}</p>}
      </div>
      {action && <div className="ui-page-header-action">{action}</div>}
    </div>
  );
}
