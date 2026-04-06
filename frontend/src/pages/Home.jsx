import { Link } from "react-router-dom";

function Home() {
  return (
    <section className="hero">
      <div className="hero-copy">
        <span className="eyebrow">Phase 3 foundation</span>
        <h1>Build and manage travel plans in one place.</h1>
        <p>
          Viamora is the base platform for the thesis project&apos;s web-based travel
          planning application. This phase focuses on reliable authentication,
          trip storage, and a clean structure for future recommendation and
          replanning features.
        </p>
        <div className="hero-actions">
          <Link className="button" to="/register">
            Create account
          </Link>
          <Link className="button button-secondary" to="/login">
            Log in
          </Link>
          <Link className="button button-secondary" to="/dashboard">
            Open dashboard
          </Link>
        </div>
      </div>
      <div className="card hero-panel">
        <h2>Included in this phase</h2>
        <ul className="simple-list">
          <li>JWT-based registration and login</li>
          <li>Protected React routes and persisted auth state</li>
          <li>Trip creation, listing, editing, and deletion</li>
          <li>PostgreSQL-ready backend with Alembic migrations</li>
        </ul>
      </div>
    </section>
  );
}

export default Home;
