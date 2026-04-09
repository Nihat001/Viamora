import { useEffect, useState } from "react";

import { fetchPlaceDetails } from "../../api/placesApi";
import Button from "./Button";

function formatRating(rating) {
  return rating ? `Rating ${rating}` : "Rating unavailable";
}

function PlaceSearchPanel({
  title,
  helperText,
  onSearch,
  onSelect,
  selectedPlaceId,
  selectionButtonLabel = "Use this place",
  allowEmptyQuery = false,
  autoSearch = false,
  emptyMessage = "No places found.",
  initialVisibleCount = null,
  panelClassName = "",
}) {
  const [query, setQuery] = useState("");
  const [type, setType] = useState("");
  const [results, setResults] = useState([]);
  const [detailsById, setDetailsById] = useState({});
  const [expandedPlaceId, setExpandedPlaceId] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [hasSearched, setHasSearched] = useState(false);
  const [showAllResults, setShowAllResults] = useState(false);

  async function runSearch(searchQuery = query, searchType = type) {
    if (!allowEmptyQuery && !searchQuery.trim()) {
      setError("Enter a search term to find places.");
      return;
    }

    setError("");
    setIsLoading(true);
    setHasSearched(true);

    try {
      const response = await onSearch({ q: searchQuery.trim(), type: searchType.trim() });
      setResults(response);
      setShowAllResults(false);
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to search places.");
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    if (autoSearch) {
      runSearch("", "");
    }
  }, []);

  async function toggleDetails(placeId) {
    if (expandedPlaceId === placeId) {
      setExpandedPlaceId(null);
      return;
    }

    setExpandedPlaceId(placeId);
    if (detailsById[placeId]) {
      return;
    }

    try {
      const details = await fetchPlaceDetails(placeId);
      setDetailsById((current) => ({ ...current, [placeId]: details }));
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to load place details.");
    }
  }

  function handleSubmit(event) {
    event.preventDefault();
    runSearch();
  }

  const visibleResults =
    initialVisibleCount && !showAllResults ? results.slice(0, initialVisibleCount) : results;
  const hiddenResultCount =
    initialVisibleCount && results.length > initialVisibleCount
      ? results.length - initialVisibleCount
      : 0;

  return (
    <section className={`card place-search-panel ${panelClassName}`.trim()}>
      <div className="section-heading">
        <div>
          <h3>{title}</h3>
          {helperText ? <p className="muted-text">{helperText}</p> : null}
        </div>
      </div>

      <form className="place-search-form" onSubmit={handleSubmit}>
        <input
          type="text"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search for a city, museum, restaurant, landmark..."
        />
        <input
          type="text"
          value={type}
          onChange={(event) => setType(event.target.value)}
          placeholder="Optional category"
        />
        <Button type="submit" disabled={isLoading}>
          {isLoading ? "Searching..." : "Search"}
        </Button>
      </form>

      {error ? <p className="feedback error-text">{error}</p> : null}

      {hasSearched && results.length === 0 && !isLoading ? (
        <p className="muted-text">{emptyMessage}</p>
      ) : null}

      <div className="place-result-list">
        {visibleResults.map((place) => {
          const details = detailsById[place.external_place_id];
          const isSelected = selectedPlaceId === place.external_place_id;

          return (
            <article className="place-result-card" key={place.external_place_id}>
              <div className="place-result-header">
                <div>
                  <h4>{place.name}</h4>
                  <p className="muted-text">{place.formatted_address || "Address unavailable"}</p>
                </div>
                <span className="status-chip item-chip">
                  {place.primary_type || place.types?.[0] || "place"}
                </span>
              </div>

              <div className="item-meta">
                <p>{formatRating(place.rating)}</p>
                <p>
                  {place.latitude && place.longitude
                    ? `${place.latitude}, ${place.longitude}`
                    : "Coordinates unavailable"}
                </p>
              </div>

              <div className="action-row compact-row">
                <Button
                  type="button"
                  variant={isSelected ? "secondary" : "primary"}
                  onClick={() => onSelect(place)}
                >
                  {isSelected ? "Selected" : selectionButtonLabel}
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => toggleDetails(place.external_place_id)}
                >
                  {expandedPlaceId === place.external_place_id ? "Hide details" : "View details"}
                </Button>
              </div>

              {expandedPlaceId === place.external_place_id && details ? (
                <div className="place-detail-box">
                  {details.editorial_summary ? <p>{details.editorial_summary}</p> : null}
                  {details.opening_info?.length ? (
                    <ul className="simple-list compact-list">
                      {details.opening_info.map((entry) => (
                        <li key={entry}>{entry}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="muted-text">Opening hours unavailable.</p>
                  )}
                  {details.google_maps_uri ? (
                    <a href={details.google_maps_uri} target="_blank" rel="noreferrer">
                      View in Google Maps
                    </a>
                  ) : null}
                </div>
              ) : null}
            </article>
          );
        })}
      </div>

      {hiddenResultCount > 0 ? (
        <div className="panel-footer-actions">
          <Button type="button" variant="secondary" onClick={() => setShowAllResults((value) => !value)}>
            {showAllResults ? "Show fewer" : `Show ${hiddenResultCount} more`}
          </Button>
        </div>
      ) : null}
    </section>
  );
}

export default PlaceSearchPanel;
