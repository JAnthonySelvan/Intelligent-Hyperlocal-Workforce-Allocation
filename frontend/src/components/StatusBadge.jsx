const TONE_CLASS_MAP = {
  neutral: "ui-badge ui-badge-neutral",
  primary: "ui-badge ui-badge-primary",
  secondary: "ui-badge ui-badge-secondary",
  success: "ui-badge ui-badge-success",
  warning: "ui-badge ui-badge-warning",
  error: "ui-badge ui-badge-error",
};

export default function StatusBadge({ children, tone = "neutral", className = "" }) {
  const baseClass = TONE_CLASS_MAP[tone] || TONE_CLASS_MAP.neutral;
  return <span className={`${baseClass} ${className}`.trim()}>{children}</span>;
}
