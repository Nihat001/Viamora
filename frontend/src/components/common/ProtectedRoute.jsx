import { Navigate, Outlet, useLocation } from "react-router-dom";

import PageState from "./PageState";
import { useAuth } from "../../context/AuthContext";

function ProtectedRoute({ requireAdmin = false }) {
  const { isAuthenticated, isLoading, user } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return <PageState title="Loading" message="Checking your session..." />;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  if (requireAdmin && !user?.is_admin) {
    return (
      <PageState
        title="Admin access required"
        message="This area is restricted to administrator accounts."
      />
    );
  }

  return <Outlet />;
}

export default ProtectedRoute;
