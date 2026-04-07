import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import { createItineraryItem, deleteItineraryItem, updateItineraryItem } from "../api/itineraryApi";
import { deleteTrip, fetchTrip, updateTrip } from "../api/tripApi";
import Button from "../components/common/Button";
import PageState from "../components/common/PageState";
import ItineraryItemForm from "../components/forms/ItineraryItemForm";
import TripForm from "../components/forms/TripForm";

function formatCurrency(value) {
  return value !== null && value !== undefined && value !== "" ? `$${value}` : "Not set";
}

function formatTimeRange(item) {
  if (item.start_time && item.end_time) {
    return `${item.start_time} - ${item.end_time}`;
  }

  if (item.start_time) {
    return `Starts at ${item.start_time}`;
  }

  if (item.end_time) {
    return `Ends by ${item.end_time}`;
  }

  return "Time not set";
}

function TripDetails() {
  const [trip, setTrip] = useState(null);
  const [error, setError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isTripSubmitting, setIsTripSubmitting] = useState(false);
  const [isItemSubmitting, setIsItemSubmitting] = useState(false);
  const [isEditingTrip, setIsEditingTrip] = useState(false);
  const [activeAddDayId, setActiveAddDayId] = useState(null);
  const [editingItemId, setEditingItemId] = useState(null);
  const { tripId } = useParams();
  const navigate = useNavigate();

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

  useEffect(() => {
    loadTrip();
  }, [tripId]);

  async function handleTripUpdate(payload) {
    setError("");
    setSuccessMessage("");
    setIsTripSubmitting(true);

    try {
      const updatedTrip = await updateTrip(tripId, payload);
      setTrip(updatedTrip);
      setIsEditingTrip(false);
      setSuccessMessage("Trip updated.");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to update trip.");
    } finally {
      setIsTripSubmitting(false);
    }
  }

  async function handleDeleteTrip() {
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

  async function handleCreateItem(dayId, payload) {
    setError("");
    setSuccessMessage("");
    setIsItemSubmitting(true);

    try {
      await createItineraryItem(tripId, dayId, payload);
      await loadTrip();
      setActiveAddDayId(null);
      setSuccessMessage("Itinerary item added.");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to add itinerary item.");
    } finally {
      setIsItemSubmitting(false);
    }
  }

  async function handleUpdateItem(itemId, payload) {
    setError("");
    setSuccessMessage("");
    setIsItemSubmitting(true);

    try {
      await updateItineraryItem(itemId, payload);
      await loadTrip();
      setEditingItemId(null);
      setSuccessMessage("Itinerary item updated.");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to update itinerary item.");
    } finally {
      setIsItemSubmitting(false);
    }
  }

  async function handleDeleteItem(itemId) {
    const confirmed = window.confirm("Delete this itinerary item?");
    if (!confirmed) {
      return;
    }

    try {
      await deleteItineraryItem(itemId);
      await loadTrip();
      setSuccessMessage("Itinerary item deleted.");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to delete itinerary item.");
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
          <span className="eyebrow">Trip planner</span>
          <h1>{trip.title}</h1>
        </div>
        <div className="action-row">
          <Button variant="secondary" onClick={() => setIsEditingTrip((value) => !value)}>
            {isEditingTrip ? "Cancel" : "Edit trip"}
          </Button>
          <Button className="danger-button" onClick={handleDeleteTrip}>
            Delete trip
          </Button>
        </div>
      </div>

      {successMessage ? <p className="feedback success-text">{successMessage}</p> : null}
      {error ? <p className="feedback error-text">{error}</p> : null}

      {isEditingTrip ? (
        <TripForm
          initialValues={trip}
          onSubmit={handleTripUpdate}
          isSubmitting={isTripSubmitting}
          submitLabel="Save changes"
        />
      ) : (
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
              <p className="text-capitalize">{trip.status}</p>
            </div>
            <div>
              <h2>Budget</h2>
              <p>{formatCurrency(trip.total_budget)}</p>
            </div>
          </div>
          <div>
            <h2>Notes</h2>
            <p>{trip.notes || "No notes added yet."}</p>
          </div>
        </article>
      )}

      <section className="stack">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Day-by-day plan</span>
            <h2>Trip days</h2>
          </div>
        </div>

        {trip.trip_days.map((day) => (
          <article className="card day-card" key={day.id}>
            <div className="day-card-header">
              <div>
                <h3>
                  Day {day.day_number}
                </h3>
                <p className="muted-text">{day.date}</p>
              </div>
              <Button
                variant="secondary"
                onClick={() =>
                  setActiveAddDayId((current) => (current === day.id ? null : day.id))
                }
              >
                {activeAddDayId === day.id ? "Cancel" : "Add item"}
              </Button>
            </div>

            {activeAddDayId === day.id ? (
              <div className="day-form-panel">
                <ItineraryItemForm
                  onSubmit={(payload) => handleCreateItem(day.id, payload)}
                  onCancel={() => setActiveAddDayId(null)}
                  isSubmitting={isItemSubmitting}
                  submitLabel="Add item"
                />
              </div>
            ) : null}

            {day.itinerary_items.length === 0 ? (
              <p className="muted-text">
                No itinerary items for this day yet. Add the first stop to begin planning.
              </p>
            ) : (
              <div className="day-items">
                {day.itinerary_items.map((item) => (
                  <div className="itinerary-item-card" key={item.id}>
                    {editingItemId === item.id ? (
                      <ItineraryItemForm
                        initialValues={item}
                        onSubmit={(payload) => handleUpdateItem(item.id, payload)}
                        onCancel={() => setEditingItemId(null)}
                        isSubmitting={isItemSubmitting}
                        submitLabel="Save item"
                      />
                    ) : (
                      <>
                        <div className="item-header">
                          <div>
                            <h4>{item.title}</h4>
                            <p className="muted-text">{item.place_name}</p>
                          </div>
                          <span className="status-chip item-chip">
                            {item.item_type || "planned item"}
                          </span>
                        </div>
                        <div className="item-meta">
                          <p>{formatTimeRange(item)}</p>
                          <p>{formatCurrency(item.estimated_cost)}</p>
                        </div>
                        {item.notes ? <p>{item.notes}</p> : null}
                        <div className="action-row compact-row">
                          <Button
                            variant="secondary"
                            onClick={() => setEditingItemId(item.id)}
                          >
                            Edit item
                          </Button>
                          <Button
                            className="danger-button"
                            onClick={() => handleDeleteItem(item.id)}
                          >
                            Delete item
                          </Button>
                        </div>
                      </>
                    )}
                  </div>
                ))}
              </div>
            )}
          </article>
        ))}
      </section>
    </section>
  );
}

export default TripDetails;
