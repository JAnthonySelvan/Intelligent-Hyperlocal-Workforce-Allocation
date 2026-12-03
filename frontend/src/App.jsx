import { useState } from "react";
import ServiceRequestPage from "./pages/ServiceRequestPage";

export default function App() {
  const [persistedRequestId, setPersistedRequestId] = useState(null);

  const handleRequestPersisted = (requestId) => {
    setPersistedRequestId(requestId);
  };

  return (
    <ServiceRequestPage
      persistedRequestId={persistedRequestId}
      onRequestPersisted={handleRequestPersisted}
    />
  );
}
