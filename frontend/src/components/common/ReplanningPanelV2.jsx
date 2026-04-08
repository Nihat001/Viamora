import { useState } from "react";

import { applyReplanningSuggestion, fetchReplanningPreview } from "../../api/replanningApi";
import Button from "./Button";

function ReplanningPanelV2({ tripId, onTripUpdated, onMessage }) {
  const [preview, setPreview] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isApplyingId, setIsApplyingId] = useState(null);
  const [error, setError] = useState("");

  async function loadPreview() {
    setError("");
    setIsLoading(true);

    try {
      const response = await fetchReplanningPreview(tripId);
      setPreview(response);
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to analyze replanning suggestions.");
    } finally {
      setIsLoading(false);
    }
  }

  async function handleApplySuggestion(suggestionId) {
    setError("");
    setIsApplyingId(suggestionId);

    try {
      const response = await applyReplanningSuggestion(tripId, suggestionId);
      onTripUpdated(response.trip);
      onMessage(response.message);
      await loadPreview();
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to apply replanning suggestion.");
    } finally {
      setIsApplyingId(null);
    }
  }

  return (
    <section className="card replanning-panel">
      <div className="section-heading">
        <div>
          <span className="eyebrow">Adaptive Replanning</span>
          <h2>Conflicts and alternatives</h2>
        </div>
        <Button type="button" onClick={loadPreview} disabled={isLoading}>
          {isLoading ? "Analyzing..." : "Analyze plan"}
        </Button>
      </div>

      <p className="muted-text">
        Review detected itinerary conflicts and ranked suggestions before applying any change.
      </p>

      {error ? <p className="feedback error-text">{error}</p> : null}

      {preview?.notes?.length ? (
        <div className="replanning-notes">
          {preview.notes.map((note) => (
            <p key={note} className="muted-text planner-note">
              {note}
            </p>
          ))}
        </div>
      ) : null}

      {preview ? (
        <div className="replanning-grid">
          <div className="replanning-column">
            <h3>Detected conflicts</h3>
            {preview.conflicts.length === 0 ? (
              <p className="muted-text">No major conflicts detected right now.</p>
            ) : (
              preview.conflicts.map((conflict) => (
                <article className="replanning-card" key={conflict.id}>
                  <div className="recommendation-header">
                    <div>
                      <strong>{conflict.conflict_type.replaceAll("_", " ")}</strong>
                      <p className="muted-text">
                        {conflict.day_number ? `Day ${conflict.day_number}` : "Trip-wide"}
                      </p>
                    </div>
                    <span className="status-chip">{conflict.severity}</span>
                  </div>
                  <p>{conflict.summary}</p>
                </article>
              ))
            )}
          </div>

          <div className="replanning-column">
            <h3>Suggested actions</h3>
            {preview.suggestions.length === 0 ? (
              <p className="muted-text">No replanning suggestions were generated.</p>
            ) : (
              preview.suggestions.map((suggestion) => (
                <article className="replanning-card" key={suggestion.id}>
                  <div className="recommendation-header">
                    <div>
                      <strong>{suggestion.proposal_summary}</strong>
                      <p className="muted-text">
                        {suggestion.target_day_number
                          ? `Target Day ${suggestion.target_day_number}`
                          : suggestion.action_type.replaceAll("_", " ")}
                      </p>
                    </div>
                    <span className="status-chip">{suggestion.score}</span>
                  </div>
                  <p>{suggestion.explanation_text}</p>
                  {suggestion.replacement_place_name ? (
                    <p className="muted-text">
                      Replacement: {suggestion.replacement_place_name}
                      {suggestion.replacement_place_type ? ` - ${suggestion.replacement_place_type}` : ""}
                    </p>
                  ) : null}
                  <div className="recommendation-breakdown">
                    <span>Resolve {suggestion.score_breakdown.resolution_gain}</span>
                    <span>Weather {suggestion.score_breakdown.weather_improvement}</span>
                    <span>Schedule {suggestion.score_breakdown.schedule_recovery}</span>
                    <span>Route {suggestion.score_breakdown.route_improvement}</span>
                    <span>Budget {suggestion.score_breakdown.budget_improvement}</span>
                  </div>
                  <div className="action-row compact-row">
                    <Button
                      type="button"
                      onClick={() => handleApplySuggestion(suggestion.id)}
                      disabled={isApplyingId === suggestion.id}
                    >
                      {isApplyingId === suggestion.id ? "Applying..." : "Apply suggestion"}
                    </Button>
                  </div>
                </article>
              ))
            )}
          </div>
        </div>
      ) : null}
    </section>
  );
}

export default ReplanningPanelV2;
