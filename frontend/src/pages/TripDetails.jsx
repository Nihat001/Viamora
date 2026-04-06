import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import { deleteTrip, fetchTrip, updateTrip } from "../api/tripApi";
import Button from "../components/common/Button";
import PageState from "../components/common/PageState";
import TripForm from "../components/forms/TripForm";

function TripDetails() {
  const [trip, setTrip] = useState(null);
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isEditing, setIsEditing] = useState(false);
  const { tripId } = useParams();
  const navigate = useNavigate();

  useEffect(() => {
    async function loadTrip() {
      try {
        const response = await fetchTrip(tripId);
        setTrip(response);
      } catch (requestError) {
        setError(requestError.response?.data?.detail ?? "Failed to load trip.");
      } finally {
        setIsLoading(false);
      }
    }

    loadTrip();
  }, [tripId]);

  async function handleUpdate(payload) {
    setError("");
    setIsSubmitting(true);

    try {
      const updatedTrip = await updateTrip(tripId, payload);
      setTrip(updatedTrip);
      setIsEditing(false);
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to update trip.");
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleDelete() {
    const confirmed = window.confirm("Delete this trip permanently?");
    if (!confirmed) {
      return;
    }

    try {
      await deleteTrip(tripId);
      navigate("/dashboard");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to delete trip.");
    }
  }

  if (isLoading) {
    return <PageState title="Loading trip" message="Fetching trip details..." />;
  }

  if (!trip) {
    return <PageState title="Trip not found" message={error || "The trip could not be found."} />;
  }

  return (
    <section className="stack">
      <div className="section-heading">
        <div>
          <span className="eyebrow">Trip details</span>
          <h1>{trip.title}</h1>
        </div>
        <div className="action-row">
          <Button variant="secondary" onClick={() => setIsEditing((value) => !value)}>
            {isEditing ? "Cancel" : "Edit trip"}
          </Button>
          <Button className="danger-button" onClick={handleDelete}>
            Delete trip
          </Button>
        </div>
      </div>

      {error ? <p className="feedback error-text">{error}</p> : null}

      {isEditing ? (
        <TripForm
          initialValues={trip}
          onSubmit={handleUpdate}
          isSubmitting={isSubmitting}
          submitLabel="Save changes"
        />
      ) : (
        <>
          <article className="card details-card">
            <div className="details-grid">
              <div>
                <h2>Destination</h2>
                <p>{trip.destination_city}</p>
              </div>
              <div>
                <h2>Dates</h2>
                <p>
                  {trip.start_date} to {trip.end_date}
                </p>
              </div>
              <div>
                <h2>Status</h2>
                <p>{trip.status}</p>
              </div>
              <div>
                <h2>Budget</h2>
                <p>{trip.total_budget ? `$${trip.total_budget}` : "Not set"}</p>
              </div>
            </div>
            <div>
              <h2>Notes</h2>
              <p>{trip.notes || "No notes added yet."}</p>
            </div>
          </article>

          <article className="card">
            <h2>Trip days</h2>
            <ul className="simple-list">
              {trip.trip_days.map((day) => (
                <li key={day.id}>
                  Day {day.day_number}: {day.date}
                </li>
              ))}
            </ul>
          </article>

          <article className="card">
            <h2>Itinerary items</h2>
            {trip.itinerary_items.length === 0 ? (
              <p className="muted-text">
                No itinerary items yet. This table is included now so later phases can build on it.
              </p>
            ) : (
              <ul className="simple-list">
                {trip.itinerary_items.map((item) => (
                  <li key={item.id}>
                    {item.title} {item.item_type ? `(${item.item_type})` : ""}
                  </li>
                ))}
              </ul>
            )}
          </article>
        </>
      )}
    </section>
  );
}

export default TripDetails;
