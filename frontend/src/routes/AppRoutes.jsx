import { BrowserRouter, Route, Routes } from "react-router-dom";

import MainLayout from "../components/layout/MainLayout";
import ProtectedRoute from "../components/common/ProtectedRoute";
import CreateTrip from "../pages/CreateTrip";
import Dashboard from "../pages/Dashboard";
import Home from "../pages/Home";
import Login from "../pages/Login";
import Preferences from "../pages/Preferences";
import Register from "../pages/Register";
import TripDetails from "../pages/TripDetails";

function AppRoutes() {
  return (
    <BrowserRouter>
      <MainLayout>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />

          <Route element={<ProtectedRoute />}>
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/preferences" element={<Preferences />} />
            <Route path="/trips/new" element={<CreateTrip />} />
            <Route path="/trips/:tripId" element={<TripDetails />} />
          </Route>
        </Routes>
      </MainLayout>
    </BrowserRouter>
  );
}

export default AppRoutes;
