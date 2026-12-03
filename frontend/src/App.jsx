import { useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import ProtectedRoute from "./components/ProtectedRoute";
import PublicLayout from "./components/PublicLayout";
import RoleRoute from "./components/RoleRoute";
import { AuthProvider } from "./context/AuthContext";
import AdminDashboardPage from "./pages/AdminDashboardPage";
import CustomerDashboardPage from "./pages/CustomerDashboardPage";
import HelperDashboardPage from "./pages/HelperDashboardPage";
import LandingPage from "./pages/LandingPage";
import LoginPage from "./pages/LoginPage";
import ProviderDashboardPage from "./pages/ProviderDashboardPage";
import RegisterPage from "./pages/RegisterPage";
import ServiceRequestPage from "./pages/ServiceRequestPage";

export function AppRoutes() {
  const [persistedRequestId, setPersistedRequestId] = useState(null);

  const handleRequestPersisted = (requestId) => {
    setPersistedRequestId(requestId);
  };

  return (
    <AuthProvider>
      <Routes>
        <Route element={<PublicLayout />}>
          <Route path="/" element={<LandingPage />} />
          <Route
            path="/services"
            element={
              <ServiceRequestPage
                persistedRequestId={persistedRequestId}
                onRequestPersisted={handleRequestPersisted}
              />
            }
          />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/become-professional" element={<RegisterPage defaultRole="provider" />} />

          <Route element={<ProtectedRoute />}>
            <Route element={<RoleRoute allowedRoles={["customer"]} />}>
              <Route path="/customer/dashboard" element={<CustomerDashboardPage />} />
            </Route>
            <Route element={<RoleRoute allowedRoles={["provider"]} />}>
              <Route path="/provider/dashboard" element={<ProviderDashboardPage />} />
            </Route>
            <Route element={<RoleRoute allowedRoles={["helper"]} />}>
              <Route path="/helper/dashboard" element={<HelperDashboardPage />} />
            </Route>
            <Route element={<RoleRoute allowedRoles={["admin"]} />}>
              <Route path="/admin/dashboard" element={<AdminDashboardPage />} />
            </Route>
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </AuthProvider>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
