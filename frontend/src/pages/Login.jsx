import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";

import AuthForm from "../components/forms/AuthForm";
import { useAuth } from "../context/AuthContext";

function Login() {
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  async function handleSubmit(payload) {
    setError("");
    setIsSubmitting(true);

    try {
      await login(payload);
      const redirectPath = location.state?.from?.pathname ?? "/dashboard";
      navigate(redirectPath, { replace: true });
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Login failed. Please try again.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section className="auth-page">
      <AuthForm mode="login" onSubmit={handleSubmit} isSubmitting={isSubmitting} />
      {error ? <p className="feedback error-text">{error}</p> : null}
      <p className="auth-helper">
        Need an account? <Link to="/register">Register here</Link>.
      </p>
    </section>
  );
}

export default Login;
