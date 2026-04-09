import { useState } from "react";

import {
  clearTripAccommodation,
  fetchAccommodationDetails,
  fetchTripAccommodations,
  selectTripAccommodation,
} from "../../api/accommodationApi";
import Button from "./Button";

function formatRating(rating) {
  return rating ? `Rating ${rating}` : "Rating unavailable";
}

function formatPrice(result) {
  return result.price_label || "Price unavailable";
}

function AccommodationPanel({ trip, onTripUpdated, onMessage }) {
  const [results, setResults] = useState([]);
  const [detailsById, setDetailsById] = useState({});
  const [expandedId, setExpandedId] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isSelectingId, setIsSelectingId] = useState(null);
  const [error, setError] = useState("");
  const [hasSearched, setHasSearched] = useState(false);
  const [filters, setFilters] = useState({
    budgetMax: "",
    minRating: "",
    limit: "6",
  });

  async function loadAccommodations(nextFilters = filters) {
    setError("");
    setIsLoading(true);

    try {
      const response = await fetchTripAccommodations(trip.id, {
        budget_max: nextFilters.budgetMax || undefined,
        min_rating: nextFilters.minRating || undefined,
        limit: nextFilters.limit || undefined,
      });
      setResults(response);
      setHasSearched(true);
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to load accommodations.");
    } finally {
      setIsLoading(false);
    }
  }

  async function handleToggleDetails(accommodationId) {
    if (expandedId === accommodationId) {
      setExpandedId(null);
      return;
    }

    setExpandedId(accommodationId);
    if (detailsById[accommodationId]) {
      return;
    }

    try {
      const details = await fetchAccommodationDetails(accommodationId, trip.id);
      setDetailsById((current) => ({ ...current, [accommodationId]: details }));
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to load accommodation details.");
    }
  }

  async function handleSelectAccommodation(accommodationId) {
    setError("");
    setIsSelectingId(accommodationId);

    try {
      const updatedTrip = await selectTripAccommodation(trip.id, accommodationId);
      onTripUpdated(updatedTrip);
      onMessage("Accommodation selected for this trip.");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to attach accommodation.");
    } finally {
      setIsSelectingId(null);
    }
  }

  async function handleRemoveAccommodation() {
    setError("");
    setIsSelectingId("remove");

    try {
      const updatedTrip = await clearTripAccommodation(trip.id);
      onTripUpdated(updatedTrip);
      onMessage("Accommodation removed from this trip.");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to remove accommodation.");
    } finally {
      setIsSelectingId(null);
    }
  }

  function handleSubmit(event) {
    event.preventDefault();
    loadAccommodations();
  }

  const selectedAccommodation = trip.selected_accommodation;

  return (
    <section className="card accommodation-panel">
      <div className="section-heading">
        <div>
          <span className="eyebrow">Accommodation</span>
          <h2>Stay options for {trip.destination_city}</h2>
        </div>
      </div>

      <p className="muted-text">
        Compare practical lodging options for your trip dates and attach one selected stay to the planner.
      </p>

      {selectedAccommodation ? (
        <article className="selected-accommodation-card">
          <div className="recommendation-header">
            <div>
              <span className="eyebrow">Selected Stay</span>
              <h3>{selectedAccommodation.name}</h3>
              <p className="muted-text">{selectedAccommodation.address || "Address unavailable"}</p>
            </div>
            <Button
              type="button"
              variant="secondary"
              onClick={handleRemoveAccommodation}
              disabled={isSelectingId === "remove"}
            >
              {isSelectingId === "remove" ? "Removing..." : "Remove stay"}
            </Button>
          </div>
          <div className="recommendation-meta">
            <span>{formatRating(selectedAccommodation.rating)}</span>
            <span>{formatPrice(selectedAccommodation)}</span>
            <span className="text-capitalize">{selectedAccommodation.provider}</span>
          </div>
          {selectedAccommodation.amenity_summary?.length ? (
            <div className="tag-row">
              {selectedAccommodation.amenity_summary.map((amenity) => (
                <span className="status-chip" key={amenity}>
                  {amenity}
                </span>
              ))}
            </div>
          ) : null}
          {selectedAccommodation.comparison_summary ? (
            <p className="muted-text">{selectedAccommodation.comparison_summary}</p>
          ) : null}
        </article>
      ) : (
        <p className="muted-text">No accommodation selected yet.</p>
      )}

      <form className="accommodation-filter-grid" onSubmit={handleSubmit}>
        <input
          type="number"
          min="0"
          step="0.01"
          placeholder="Optional max total price"
          value={filters.budgetMax}
          onChange={(event) => setFilters((current) => ({ ...current, budgetMax: event.target.value }))}
        />
        <input
          type="number"
          min="0"
          max="5"
          step="0.1"
          placeholder="Min rating"
          value={filters.minRating}
          onChange={(event) => setFilters((current) => ({ ...current, minRating: event.target.value }))}
        />
        <input
          type="number"
          min="1"
          max="12"
          step="1"
          placeholder="Limit"
          value={filters.limit}
          onChange={(event) => setFilters((current) => ({ ...current, limit: event.target.value }))}
        />
        <Button type="submit" disabled={isLoading}>
          {isLoading ? "Searching..." : "Find stays"}
        </Button>
      </form>

      {error ? <p className="feedback error-text">{error}</p> : null}

      {!hasSearched ? (
        <div className="empty-panel-state">
          <p className="muted-text">
            Choose your filters and press <strong>Find stays</strong> when you are ready to compare
            accommodation options for this trip.
          </p>
        </div>
      ) : results.length === 0 && !isLoading ? (
        <p className="muted-text">No accommodation options matched the current filters.</p>
      ) : (
        <div className="recommendation-list">
          {results.map((result) => {
            const details = detailsById[result.external_accommodation_id];
            const isSelected = selectedAccommodation?.external_accommodation_id === result.external_accommodation_id;

            return (
              <article className="recommendation-card" key={result.external_accommodation_id}>
                <div className="recommendation-header">
                  <div>
                    <h3>{result.name}</h3>
                    <p className="muted-text">{result.address || "Address unavailable"}</p>
                  </div>
                  <span className="status-chip">{result.comparison_score ?? "Stay"}</span>
                </div>

                <div className="recommendation-meta">
                  <span>{formatRating(result.rating)}</span>
                  <span>{formatPrice(result)}</span>
                  <span>{result.location_fit_label || "location available"}</span>
                </div>

                {result.stay_tags?.length ? (
                  <div className="tag-row">
                    {result.stay_tags.map((tag) => (
                      <span className="status-chip" key={tag}>
                        {tag}
                      </span>
                    ))}
                  </div>
                ) : null}

                {result.comparison_summary ? <p>{result.comparison_summary}</p> : null}

                <div className="action-row compact-row">
                  <Button
                    type="button"
                    variant={isSelected ? "secondary" : "primary"}
                    onClick={() => handleSelectAccommodation(result.external_accommodation_id)}
                    disabled={isSelectingId === result.external_accommodation_id}
                  >
                    {isSelected
                      ? "Selected"
                      : isSelectingId === result.external_accommodation_id
                        ? "Selecting..."
                        : "Select stay"}
                  </Button>
                  <Button
                    type="button"
                    variant="secondary"
                    onClick={() => handleToggleDetails(result.external_accommodation_id)}
                  >
                    {expandedId === result.external_accommodation_id ? "Hide details" : "View details"}
                  </Button>
                </div>

                {expandedId === result.external_accommodation_id && details ? (
                  <div className="place-detail-box">
                    {details.details_summary ? <p>{details.details_summary}</p> : null}
                    <div className="recommendation-meta">
                      <span>{details.check_in_date || trip.start_date}</span>
                      <span>{details.check_out_date || trip.end_date}</span>
                      <span>{details.stay_nights ? `${details.stay_nights} nights` : "Stay duration set"}</span>
                    </div>
                    {details.amenity_summary?.length ? (
                      <div className="tag-row">
                        {details.amenity_summary.map((amenity) => (
                          <span className="status-chip" key={amenity}>
                            {amenity}
                          </span>
                        ))}
                      </div>
                    ) : null}
                  </div>
                ) : null}
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}

export default AccommodationPanel;
