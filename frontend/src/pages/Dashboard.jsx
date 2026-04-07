import { Link } from "react-router-dom";
import { useEffect, useState } from "react";

import { fetchTrips } from "../api/tripApi";
import PageState from "../components/common/PageState";

function formatCurrency(value) {
  return value !== null && value !== undefined && value !== "" ? `$${value}` : "Not set";
}

function Dashboard() {
  const [trips, setTrips] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    async function loadTrips() {
      try {
        const response = await fetchTrips();
        setTrips(response);
      } catch (requestError) {
        setError(requestError.response?.data?.detail ?? "Failed to load trips.");
      } finally {
        setIsLoading(false);
      }
    }

    loadTrips();
  }, []);

  if (isLoading) {
    return <PageState title="Loading trips" message="Fetching your saved trips..." />;
  }

  if (error) {
    return <PageState title="Unable to load dashboard" message={error} />;
  }

  return (
    <section className="stack">
      <div className="section-heading">
        <div>
          <span className="eyebrow">Dashboard</span>
          <h1>Your trips</h1>
        </div>
        <div className="action-row dashboard-actions">
          <Link to="/preferences" className="button button-secondary">
            Preferences
          </Link>
          <Link to="/trips/new" className="button">
            Create trip
          </Link>
        </div>
      </div>

      {trips.length === 0 ? (
        <section className="card">
          <h2>No trips yet</h2>
          <p>Create your first trip to start building your itinerary foundation.</p>
        </section>
      ) : (
        <div className="card-grid">
          {trips.map((trip) => (
            <article className="card trip-card" key={trip.id}>
              <div className="trip-card-header">
                <h2>{trip.title}</h2>
                <span className={`status-chip status-${trip.status}`}>{trip.status}</span>
              </div>
              <p>{trip.destination_city}</p>
              <p className="muted-text">
                {trip.start_date} to {trip.end_date}
              </p>
              <p className="muted-text">
                Budget: {formatCurrency(trip.total_budget)}
              </p>
              <Link to={`/trips/${trip.id}`} className="button button-secondary">
                View details
              </Link>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

export default Dashboard;
