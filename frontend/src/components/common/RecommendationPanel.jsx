import { useState } from "react";

import { fetchTripRecommendations } from "../../api/recommendationApi";
import Button from "./Button";

function formatScore(score) {
  return score !== null && score !== undefined ? `${score}/100` : "Score unavailable";
}

function RecommendationPanel({ tripId, tripDays, onSelectRecommendation }) {
  const [category, setCategory] = useState("");
  const [day, setDay] = useState("");
  const [limit, setLimit] = useState("6");
  const [results, setResults] = useState([]);
  const [notes, setNotes] = useState([]);
  const [targetDayNumber, setTargetDayNumber] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [hasLoaded, setHasLoaded] = useState(false);
  const [error, setError] = useState("");

  async function handleLoadRecommendations(event) {
    event?.preventDefault();
    setError("");
    setIsLoading(true);

    try {
      const response = await fetchTripRecommendations(tripId, {
        category: category || undefined,
        day: day || undefined,
        limit: Number(limit) || 6,
      });
      setResults(response.recommendations ?? []);
      setNotes(response.notes ?? []);
      setTargetDayNumber(response.target_day_number ?? null);
      setHasLoaded(true);
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to load recommendations.");
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <section className="card recommendation-panel">
      <div className="section-heading">
        <div>
          <span className="eyebrow">Recommendation Engine v1</span>
          <h2>Suggested places</h2>
        </div>
      </div>

      <p className="muted-text">
        Generate ranked, explainable suggestions using your preferences, trip context, budget,
        weather, and current schedule.
      </p>

      <form className="recommendation-filter-grid" onSubmit={handleLoadRecommendations}>
        <label className="field">
          <span>Category</span>
          <input
            name="category"
            value={category}
            onChange={(event) => setCategory(event.target.value)}
            placeholder="museum, food, park..."
          />
        </label>

        <label className="field">
          <span>Trip day</span>
          <select name="day" value={day} onChange={(event) => setDay(event.target.value)}>
            <option value="">Auto-select best day</option>
            {tripDays.map((tripDay) => (
              <option key={tripDay.id} value={tripDay.day_number}>
                Day {tripDay.day_number} ({tripDay.date})
              </option>
            ))}
          </select>
        </label>

        <label className="field">
          <span>Limit</span>
          <select name="limit" value={limit} onChange={(event) => setLimit(event.target.value)}>
            {[4, 6, 8, 10].map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </label>

        <div className="recommendation-actions">
          <Button type="submit" disabled={isLoading}>
            {isLoading ? "Scoring..." : "Get recommendations"}
          </Button>
        </div>
      </form>

      {error ? <p className="feedback error-text">{error}</p> : null}

      {notes.length ? (
        <div className="recommendation-notes">
          {notes.map((note) => (
            <p key={note} className="muted-text planner-note">
              {note}
            </p>
          ))}
        </div>
      ) : null}

      {hasLoaded && results.length === 0 && !error ? (
        <p className="muted-text">
          No recommendations were available for this trip context right now. Try a broader category
          or rerun after checking your provider keys.
        </p>
      ) : null}

      <div className="recommendation-list">
        {results.map((recommendation) => (
          <article className="recommendation-card" key={recommendation.external_place_id}>
            <div className="recommendation-header">
              <div>
                <h3>{recommendation.name}</h3>
                <p className="muted-text">
                  {recommendation.primary_type || recommendation.types?.[0] || "Suggested place"}
                </p>
              </div>
              <span className="status-chip">{formatScore(recommendation.score)}</span>
            </div>

            <p className="muted-text">
              {recommendation.formatted_address || "Address unavailable"}
            </p>
            <p>{recommendation.explanation_text}</p>

            <div className="recommendation-meta">
              <span>Budget: {recommendation.budget_fit_label || "unknown"}</span>
              <span>Weather: {recommendation.weather_fit_label || "unknown"}</span>
              <span>Distance: {recommendation.proximity_label || "unknown"}</span>
              <span>Schedule: {recommendation.schedule_fit_label || "unknown"}</span>
              <span>
                Target: Day {recommendation.target_day_number || targetDayNumber || "auto"}
              </span>
            </div>

            <div className="recommendation-breakdown">
              <span>Interest {recommendation.score_breakdown.interest_match}</span>
              <span>Budget {recommendation.score_breakdown.budget_fit}</span>
              <span>Weather {recommendation.score_breakdown.weather_fit}</span>
              <span>Proximity {recommendation.score_breakdown.proximity_fit}</span>
              <span>Time {recommendation.score_breakdown.time_fit}</span>
              <span>Category {recommendation.score_breakdown.category_fit}</span>
            </div>

            <div className="action-row compact-row">
              <Button
                type="button"
                onClick={() =>
                  onSelectRecommendation(
                    recommendation,
                    recommendation.target_day_number || targetDayNumber || null,
                  )
                }
              >
                Use in planner
              </Button>
              {recommendation.google_maps_uri ? (
                <a href={recommendation.google_maps_uri} target="_blank" rel="noreferrer">
                  Open in Google Maps
                </a>
              ) : null}
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

export default RecommendationPanel;
