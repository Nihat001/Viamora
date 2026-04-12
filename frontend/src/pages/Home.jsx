import { Link } from "react-router-dom";

import { useAuth } from "../context/AuthContext";

function Home() {
  const { isAuthenticated } = useAuth();

  const primaryActions = isAuthenticated
    ? [
        { to: "/dashboard", label: "Open dashboard", variant: "primary" },
        { to: "/trips/new", label: "Create trip", variant: "secondary" },
        { to: "/dashboard", label: "View trips", variant: "secondary" },
      ]
    : [
        { to: "/register", label: "Create account", variant: "primary" },
        { to: "/login", label: "Log in", variant: "secondary" },
      ];

  const featureGroups = [
    "Trip planning",
    "Place search",
    "Weather-aware planning",
    "Explainable recommendations",
    "Adaptive replanning",
    "Accommodation selection",
    "AI planner assistant",
  ];

  return (
    <section className="home-shell">
      <section className="hero hero-polished">
        <div className="hero-copy hero-copy-polished">
          <span className="eyebrow">Smart travel planning, kept practical</span>
          <h1>Plan complete trips with real places, grounded suggestions, and clear control.</h1>
          <p className="hero-lead">
            Viamora helps travelers turn scattered ideas into a structured day-by-day itinerary.
            It brings planning, place discovery, weather context, recommendations, replanning,
            accommodation selection, and AI assistance into one bright, presentation-ready workspace.
          </p>
          <p className="hero-supporting">
            The goal is simple: reduce planning friction while keeping every decision transparent
            and in the user&apos;s hands.
          </p>
          <div className="hero-actions">
            {primaryActions.map((action) => (
              <Link
                key={action.label}
                className={`button ${action.variant === "secondary" ? "button-secondary" : ""}`.trim()}
                to={action.to}
              >
                {action.label}
              </Link>
            ))}
          </div>

          <div className="hero-micro-grid">
            <article className="card hero-micro-card">
              <span className="eyebrow">Problem solved</span>
              <p>
                Viamora connects trip ideas, daily schedules, and planning context so users do not
                need to juggle multiple disconnected tools.
              </p>
            </article>
            <article className="card hero-micro-card">
              <span className="eyebrow">Value</span>
              <p>
                Recommendations and replanning stay explainable, while the planner still supports
                direct manual control for every trip decision.
              </p>
            </article>
          </div>
        </div>
        <div className="card hero-panel hero-feature-panel">
          <div className="hero-panel-header">
            <span className="eyebrow">Core capabilities</span>
            <h2>Everything needed to shape a practical travel plan</h2>
            <p className="muted-text">
              A clean planning surface for exploring options, refining a schedule, and keeping the
              trip grounded in real-world context.
            </p>
          </div>
          <div className="feature-list-grid">
            {featureGroups.map((feature) => (
              <div className="feature-list-item" key={feature}>
                <span className="feature-list-dot" />
                <span>{feature}</span>
              </div>
            ))}
          </div>
          <div className="hero-panel-footer">
            <p className="muted-text">
              As of late 2025, over 850 million people worldwide use travel apps to plan, book,
              and find recommendations, with a significant shift toward AI-powered
              personalization. Over 90% of global travelers rely on some form of digital AI
              planners to curate trip experiences, marking a significant shift toward
              personalized, algorithm-driven suggestions.
            </p>
          </div>
        </div>
      </section>
    </section>
  );
}

export default Home;
