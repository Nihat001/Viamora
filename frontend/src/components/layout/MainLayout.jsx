import { Link, NavLink } from "react-router-dom";
import logoMain from "../../assets/logos/logo-main-transparent.png";
import logoMobile from "../../assets/logos/logo-mobile-transparent.png";

import { useAuth } from "../../context/AuthContext";

function MainLayout({ children }) {
  const { isAuthenticated, logout, user } = useAuth();

  return (
    <div className="app-shell">
      <header className="topbar">
        <Link to="/" className="brand">
          <picture>
            <source media="(max-width: 800px)" srcSet={logoMobile} />
            <img src={logoMain} alt="Viamora" className="brand-logo" />
          </picture>
        </Link>

        <nav className="nav-links">
          <NavLink to="/">Home</NavLink>
          {isAuthenticated ? (
            <>
              <NavLink to="/dashboard">Dashboard</NavLink>
              <NavLink to="/preferences">Preferences</NavLink>
              <NavLink to="/trips/new">Create Trip</NavLink>
              {user?.is_admin ? <NavLink to="/admin">Admin</NavLink> : null}
              <button type="button" className="ghost-button" onClick={logout}>
                Logout
              </button>
            </>
          ) : (
            <>
              <NavLink to="/login">Login</NavLink>
              <NavLink to="/register">Register</NavLink>
            </>
          )}
        </nav>
      </header>

      <main className="page-shell">
        {isAuthenticated && user ? (
          <section className="welcome-banner">
            <p>Signed in as {user.full_name}</p>
          </section>
        ) : null}
        {children}
      </main>
    </div>
  );
}

export default MainLayout;
