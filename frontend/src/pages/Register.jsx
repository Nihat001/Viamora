import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import AuthForm from "../components/forms/AuthForm";
import { useAuth } from "../context/AuthContext";

function Register() {
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const { register } = useAuth();
  const navigate = useNavigate();

  async function handleSubmit(payload) {
    setError("");
    setIsSubmitting(true);

    try {
      await register(payload);
      navigate("/login");
    } catch (requestError) {
      setError(
        requestError.response?.data?.detail ?? "Registration failed. Please try again.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section className="auth-page">
      <AuthForm mode="register" onSubmit={handleSubmit} isSubmitting={isSubmitting} />
      {error ? <p className="feedback error-text">{error}</p> : null}
      <p className="auth-helper">
        Already have an account? <Link to="/login">Log in here</Link>.
      </p>
    </section>
  );
}

export default Register;
