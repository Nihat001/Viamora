import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { createTrip } from "../api/tripApi";
import TripForm from "../components/forms/TripForm";

function CreateTrip() {
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const navigate = useNavigate();

  async function handleSubmit(payload) {
    setError("");
    setIsSubmitting(true);

    try {
      const trip = await createTrip(payload);
      navigate(`/trips/${trip.id}`);
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to create trip.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section className="stack">
      <div className="section-heading">
        <div>
          <span className="eyebrow">Create trip</span>
          <h1>Start a new travel plan</h1>
        </div>
      </div>
      <TripForm onSubmit={handleSubmit} isSubmitting={isSubmitting} submitLabel="Create trip" />
      {error ? <p className="feedback error-text">{error}</p> : null}
    </section>
  );
}

export default CreateTrip;
