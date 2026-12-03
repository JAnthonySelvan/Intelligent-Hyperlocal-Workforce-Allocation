import { Navigate, Outlet, useLocation } from "react-router-dom";
import LoadingSkeleton from "./LoadingSkeleton";
import { useAuth } from "../context/AuthContext";

export default function ProtectedRoute({ children }) {
  const { isAuthenticated, isAuthLoading } = useAuth();
  const location = useLocation();

  if (isAuthLoading) {
    return (
      <div className="content-container">
        <LoadingSkeleton count={2} label="Verifying authenticated session..." />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  return children || <Outlet />;
}
