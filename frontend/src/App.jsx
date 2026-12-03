import { useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import PublicLayout from "./components/PublicLayout";
import AuthPendingPage from "./pages/AuthPendingPage";
import LandingPage from "./pages/LandingPage";
import ServiceRequestPage from "./pages/ServiceRequestPage";

export function AppRoutes() {
  const [persistedRequestId, setPersistedRequestId] = useState(null);

  const handleRequestPersisted = (requestId) => {
    setPersistedRequestId(requestId);
  };

  return (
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
        <Route path="/login" element={<AuthPendingPage mode="login" />} />
        <Route path="/register" element={<AuthPendingPage mode="register" />} />
        <Route
          path="/become-professional"
          element={<AuthPendingPage mode="become-professional" />}
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
