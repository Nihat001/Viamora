import { useEffect, useState } from "react";

import { fetchPreferences, updatePreferences } from "../api/preferenceApi";
import PageState from "../components/common/PageState";
import PreferenceForm from "../components/forms/PreferenceForm";

function Preferences() {
  const [preferences, setPreferences] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  useEffect(() => {
    async function loadPreferences() {
      try {
        const response = await fetchPreferences();
        setPreferences(response);
      } catch (requestError) {
        setError(requestError.response?.data?.detail ?? "Failed to load preferences.");
      } finally {
        setIsLoading(false);
      }
    }

    loadPreferences();
  }, []);

  async function handleSubmit(payload) {
    setError("");
    setSuccessMessage("");
    setIsSubmitting(true);

    try {
      const response = await updatePreferences(payload);
      setPreferences(response);
      setSuccessMessage("Preferences saved.");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to save preferences.");
    } finally {
      setIsSubmitting(false);
    }
  }

  if (isLoading) {
    return <PageState title="Loading preferences" message="Fetching your travel profile..." />;
  }

  if (!preferences) {
    return (
      <PageState
        title="Preferences unavailable"
        message={error || "The preference profile could not be loaded."}
      />
    );
  }

  return (
    <section className="stack">
      <div className="section-heading">
        <div>
          <span className="eyebrow">Preferences</span>
          <h1>Your travel profile</h1>
        </div>
      </div>

      <article className="card">
        <p className="muted-text">
          These preferences are stored at user level and will support later recommendation
          phases. In Phase 4 they help establish a practical planning profile.
        </p>
      </article>

      <PreferenceForm
        initialValues={preferences}
        onSubmit={handleSubmit}
        isSubmitting={isSubmitting}
      />

      {successMessage ? <p className="feedback success-text">{successMessage}</p> : null}
      {error ? <p className="feedback error-text">{error}</p> : null}
    </section>
  );
}

export default Preferences;
