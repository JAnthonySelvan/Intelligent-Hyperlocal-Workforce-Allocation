import { Link, Outlet } from "react-router-dom";
import EmptyState from "./EmptyState";
import { useAuth } from "../context/AuthContext";
import { getDashboardPathForRole } from "../services/authApi";

export default function RoleRoute({ allowedRoles = [], children }) {
  const { user, isAuthenticated, isAuthLoading } = useAuth();

  if (isAuthLoading || !isAuthenticated || !user) {
    return null;
  }

  if (!allowedRoles.includes(user.role)) {
    const dashboardPath = getDashboardPathForRole(user.role);
    return (
      <div className="content-container">
        <EmptyState
          title="Role Access Restricted"
          message={`Your account role (${user.role}) does not have permission to view this workspace.`}
          action={
            <Link to={dashboardPath} className="btn-primary">
              Go to Your Dashboard
            </Link>
          }
        />
      </div>
    );
  }

  return children || <Outlet />;
}
