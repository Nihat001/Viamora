import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import {
  attachPlaceToItineraryItem,
  clearPlaceFromItineraryItem,
  createItineraryItem,
  deleteItineraryItem,
  updateItineraryItem,
} from "../api/itineraryApi";
import { fetchTripAttractions } from "../api/placesApi";
import { deleteTrip, fetchTrip, reorderTripDayItems, updateTrip } from "../api/tripApi";
import AccommodationPanel from "../components/common/AccommodationPanel";
import Button from "../components/common/Button";
import ChatPanel from "../components/common/ChatPanel";
import DayRouteMap from "../components/common/DayRouteMap";
import PlaceSearchPanel from "../components/common/PlaceSearchPanel";
import PageState from "../components/common/PageState";
import RecommendationPanel from "../components/common/RecommendationPanel";
import ReplanningPanel from "../components/common/ReplanningPanelV2";
import ItineraryItemForm from "../components/forms/ItineraryItemForm";
import TripForm from "../components/forms/TripForm";

function formatCurrency(value) {
  return value !== null && value !== undefined && value !== "" ? `$${value}` : "Not set";
}

function formatTemperature(value) {
  return value !== null && value !== undefined ? `${value} C` : "Temperature unavailable";
}

function formatDuration(seconds) {
  if (seconds === null || seconds === undefined) {
    return "Duration unavailable";
  }

  if (!seconds) {
    return "0m";
  }

  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);

  if (hours && minutes) {
    return `${hours}h ${minutes}m`;
  }

  if (hours) {
    return `${hours}h`;
  }

  return `${minutes}m`;
}

function formatDistance(distanceMeters) {
  if (distanceMeters === null || distanceMeters === undefined) {
    return "Distance unavailable";
  }

  if (distanceMeters >= 1000) {
    return `${(distanceMeters / 1000).toFixed(1)} km`;
  }

  return `${distanceMeters} m`;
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

function formatSuitabilityLabel(label, { unavailableLabel = "Unavailable" } = {}) {
  if (!label) {
    return unavailableLabel;
  }

  return label.charAt(0).toUpperCase() + label.slice(1);
}

function formatPrecipitationProbability(value) {
  if (value === null || value === undefined) {
    return "Precipitation unavailable";
  }

  return `${Math.round(Number(value) * 100)}% rain chance`;
}

function buildWeatherChipClass(label) {
  return `weather-chip weather-chip-${label || "neutral"}`;
}

function buildItemPayload(payload) {
  const {
    selected_place_external_id,
    clear_attached_place,
    ...itemPayload
  } = payload;
  return itemPayload;
}

function TripPlanner() {
  const [trip, setTrip] = useState(null);
  const [error, setError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isTripSubmitting, setIsTripSubmitting] = useState(false);
  const [isItemSubmitting, setIsItemSubmitting] = useState(false);
  const [isEditingTrip, setIsEditingTrip] = useState(false);
  const [activeAddDayId, setActiveAddDayId] = useState(null);
  const [editingItemId, setEditingItemId] = useState(null);
  const [suggestedPlaceForNewItem, setSuggestedPlaceForNewItem] = useState(null);
  const [reorderingDayId, setReorderingDayId] = useState(null);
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
      const createdItem = await createItineraryItem(tripId, dayId, buildItemPayload(payload));
      if (payload.selected_place_external_id) {
        await attachPlaceToItineraryItem(createdItem.id, payload.selected_place_external_id);
      }
      await loadTrip();
      setActiveAddDayId(null);
      setSuggestedPlaceForNewItem(null);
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
      await updateItineraryItem(itemId, buildItemPayload(payload));
      if (payload.selected_place_external_id) {
        await attachPlaceToItineraryItem(itemId, payload.selected_place_external_id);
      } else if (payload.clear_attached_place) {
        await clearPlaceFromItineraryItem(itemId);
      }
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

  async function handleMoveItem(day, itemId, direction) {
    const currentIndex = day.itinerary_items.findIndex((item) => item.id === itemId);
    const targetIndex = currentIndex + direction;

    if (currentIndex < 0 || targetIndex < 0 || targetIndex >= day.itinerary_items.length) {
      return;
    }

    const reorderedIds = day.itinerary_items.map((item) => item.id);
    [reorderedIds[currentIndex], reorderedIds[targetIndex]] = [
      reorderedIds[targetIndex],
      reorderedIds[currentIndex],
    ];

    setError("");
    setSuccessMessage("");
    setReorderingDayId(day.id);

    try {
      await reorderTripDayItems(tripId, day.id, reorderedIds);
      await loadTrip();
      setSuccessMessage("Itinerary order updated.");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to reorder itinerary items.");
    } finally {
      setReorderingDayId(null);
    }
  }

  function queueSuggestedPlace(place, preferredDayNumber = null) {
    setSuggestedPlaceForNewItem(place);
    setEditingItemId(null);
    setActiveAddDayId((current) => {
      if (preferredDayNumber) {
        const preferredDay = trip.trip_days.find((day) => day.day_number === preferredDayNumber);
        if (preferredDay) {
          return preferredDay.id;
        }
      }
      return current || trip.trip_days[0]?.id || null;
    });
  }

  function handleUseAttraction(place) {
    queueSuggestedPlace(place);
    setSuccessMessage("Attraction selected. Add the rest of the itinerary item details below.");
  }

  function handleUseRecommendation(recommendation, preferredDayNumber) {
    queueSuggestedPlace(recommendation, preferredDayNumber);
    setSuccessMessage("Recommendation selected. Add the remaining itinerary details below.");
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

      <section className="planner-summary-grid">
        <article className="card summary-tile">
          <span className="eyebrow">Planned Cost</span>
          <h3>{formatCurrency(trip.estimated_total_cost)}</h3>
          <p className="muted-text">Estimated total based on itinerary items</p>
        </article>
        <article className="card summary-tile">
          <span className="eyebrow">Scheduled Time</span>
          <h3>{formatDuration(trip.total_scheduled_duration_seconds)}</h3>
          <p className="muted-text">Total activity time with explicit start and end times</p>
        </article>
        <article className="card summary-tile">
          <span className="eyebrow">Budget</span>
          <h3>{formatCurrency(trip.total_budget)}</h3>
          <p className="muted-text">Budget target set for the trip</p>
        </article>
        <article className="card summary-tile">
          <span className="eyebrow">Selected Stay</span>
          <h3>{trip.selected_accommodation?.name || "Not selected"}</h3>
          <p className="muted-text">
            {trip.selected_accommodation?.price_label || "Accommodation not attached yet"}
          </p>
        </article>
      </section>

      <ChatPanel
        trip={trip}
        onTripUpdated={setTrip}
        onMessage={setSuccessMessage}
      />

      <section className="planner-support-grid">
        <PlaceSearchPanel
          title="Local attractions"
          helperText={`Quick picks for ${trip.destination_city}. Browse a lighter shortlist and send one directly into the itinerary form.`}
          onSearch={({ q, type }) => fetchTripAttractions(tripId, { q, type })}
          onSelect={handleUseAttraction}
          selectedPlaceId={suggestedPlaceForNewItem?.external_place_id}
          selectionButtonLabel="Use in new item"
          allowEmptyQuery
          autoSearch
          initialVisibleCount={3}
          panelClassName="compact-helper-panel"
          emptyMessage="No attractions were found for this destination."
        />

        <AccommodationPanel
          trip={trip}
          onTripUpdated={setTrip}
          onMessage={setSuccessMessage}
        />
      </section>

      <RecommendationPanel
        tripId={tripId}
        tripDays={trip.trip_days}
        onSelectRecommendation={handleUseRecommendation}
      />

      <ReplanningPanel
        tripId={tripId}
        onTripUpdated={setTrip}
        onMessage={setSuccessMessage}
      />

      <section className="stack">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Day-by-day plan</span>
            <h2>Trip days</h2>
          </div>
        </div>

        {trip.weather_coverage_note ? (
          <p className="muted-text planner-note">{trip.weather_coverage_note}</p>
        ) : null}

        {trip.trip_days.map((day) => (
          <article className="card day-card" key={day.id}>
            <div className="day-card-header">
              <div>
                <h3>
                  Day {day.day_number}
                </h3>
                <p className="muted-text">{day.date}</p>
              </div>
              <div className="action-row compact-row">
                <div className="day-metrics">
                  <span>Planned cost: {formatCurrency(day.estimated_total_cost)}</span>
                  <span>Scheduled: {formatDuration(day.scheduled_duration_seconds)}</span>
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
            </div>

            {day.weather ? (
              <div className={`weather-summary-card weather-surface-${day.weather.suitability_label || "neutral"}`}>
                <div className="weather-summary-main">
                  <div>
                    <span className="eyebrow">Weather outlook</span>
                    <h4>
                      {day.weather.forecast_available
                        ? day.weather.weather_summary || "Forecast available"
                        : "Forecast unavailable"}
                    </h4>
                  </div>
                  <span
                    className={buildWeatherChipClass(
                      day.weather.forecast_available ? day.weather.suitability_label : "neutral",
                    )}
                  >
                    {day.weather.forecast_available
                      ? formatSuitabilityLabel(day.weather.suitability_label)
                      : "Unavailable"}
                  </span>
                </div>
                <div className="weather-summary-meta">
                  <p>{formatTemperature(day.weather.temperature_celsius)}</p>
                  <p>
                    {day.weather.min_temperature_celsius !== null &&
                    day.weather.max_temperature_celsius !== null
                      ? `${day.weather.min_temperature_celsius} C to ${day.weather.max_temperature_celsius} C`
                      : "Daily range unavailable"}
                  </p>
                  <p>{formatPrecipitationProbability(day.weather.precipitation_probability)}</p>
                </div>
                {day.weather.warning_text ? (
                  <p className="weather-warning-text">{day.weather.warning_text}</p>
                ) : null}
              </div>
            ) : null}

            {activeAddDayId === day.id ? (
              <div className="day-form-panel">
                <ItineraryItemForm
                  onSubmit={(payload) => handleCreateItem(day.id, payload)}
                  onCancel={() => {
                    setActiveAddDayId(null);
                    setSuggestedPlaceForNewItem(null);
                  }}
                  isSubmitting={isItemSubmitting}
                  submitLabel="Add item"
                  forcedSelectedPlace={
                    activeAddDayId === day.id ? suggestedPlaceForNewItem : null
                  }
                />
              </div>
            ) : null}

            {day.itinerary_items.length === 0 ? (
              <p className="muted-text">
                No itinerary items for this day yet. Add the first stop to begin planning.
              </p>
            ) : (
              <div className="day-items">
                {day.itinerary_items.map((item, index) => {
                  const routeSegment = day.route_segments.find(
                    (segment) => segment.from_item_id === item.id,
                  );

                  return (
                    <div className="planner-sequence-block" key={item.id}>
                      <div className="itinerary-item-card">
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
                                <h4>
                                  {index + 1}. {item.title}
                                </h4>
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
                            {item.external_place_id ? (
                              <div className="attached-place-box">
                                <div>
                                  <p className="muted-text">
                                    {item.formatted_address || "Address unavailable"}
                                  </p>
                                  <div className="item-meta">
                                    <p>{item.primary_type || item.place_types?.[0] || "Real place"}</p>
                                    <p>{item.place_rating ? `Rating ${item.place_rating}` : "No rating"}</p>
                                  </div>
                                </div>
                                {item.google_maps_uri ? (
                                  <a href={item.google_maps_uri} target="_blank" rel="noreferrer">
                                    Open in Google Maps
                                  </a>
                                ) : null}
                              </div>
                            ) : null}
                            {item.weather_context &&
                            (item.weather_context.weather_sensitive || item.weather_context.warning_text) ? (
                              <div className="item-weather-box">
                                <div className="item-weather-header">
                                  <span
                                    className={buildWeatherChipClass(
                                      item.weather_context.suitability_label,
                                    )}
                                  >
                                    {formatSuitabilityLabel(item.weather_context.suitability_label)}
                                  </span>
                                  <span className="muted-text">
                                    {item.weather_context.weather_summary || "Weather context available"}
                                  </span>
                                </div>
                                <div className="item-meta">
                                  <p>{formatTemperature(item.weather_context.temperature_celsius)}</p>
                                  {item.weather_context.forecast_time ? (
                                    <p>
                                      Checked near{" "}
                                      {new Date(item.weather_context.forecast_time).toLocaleTimeString([], {
                                        hour: "2-digit",
                                        minute: "2-digit",
                                      })}
                                    </p>
                                  ) : null}
                                </div>
                                {item.weather_context.warning_text ? (
                                  <p className="weather-warning-text">
                                    {item.weather_context.warning_text}
                                  </p>
                                ) : null}
                              </div>
                            ) : null}
                            {item.notes ? <p>{item.notes}</p> : null}
                            <div className="action-row compact-row">
                              <Button
                                type="button"
                                variant="secondary"
                                onClick={() => handleMoveItem(day, item.id, -1)}
                                disabled={index === 0 || reorderingDayId === day.id}
                              >
                                Move up
                              </Button>
                              <Button
                                type="button"
                                variant="secondary"
                                onClick={() => handleMoveItem(day, item.id, 1)}
                                disabled={
                                  index === day.itinerary_items.length - 1 || reorderingDayId === day.id
                                }
                              >
                                Move down
                              </Button>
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

                      {routeSegment ? (
                        <div className="route-context-card">
                          <span className="eyebrow">Travel To Next Stop</span>
                          <div className="item-meta">
                            <p>{formatDuration(routeSegment.duration_seconds)}</p>
                            <p>{formatDistance(routeSegment.distance_meters)}</p>
                            <p className="text-capitalize">{routeSegment.travel_mode}</p>
                          </div>
                        </div>
                      ) : null}
                    </div>
                  );
                })}
              </div>
            )}

            <DayRouteMap
              items={day.itinerary_items}
              dayLabel={`Day ${day.day_number}`}
            />
          </article>
        ))}
      </section>
    </section>
  );
}

export default TripPlanner;
