import { useEffect, useMemo, useState } from "react";

import {
  deleteAdminChatSession,
  deleteAdminItineraryItem,
  deleteAdminTrip,
  deleteAdminUser,
  fetchAdminChatSession,
  fetchAdminChatSessions,
  fetchAdminItineraryItems,
  fetchAdminOverview,
  fetchAdminTrips,
  fetchAdminUsers,
  updateAdminItineraryItem,
  updateAdminTrip,
  updateAdminUser,
  updateAdminUserPreferences,
} from "../api/adminApi";
import Button from "../components/common/Button";
import InputField from "../components/common/InputField";
import PageState from "../components/common/PageState";
import PreferenceForm from "../components/forms/PreferenceForm";
import TripForm from "../components/forms/TripForm";

function formatCurrency(value) {
  return value !== null && value !== undefined && value !== "" ? `$${value}` : "Not set";
}

function formatDateRange(startDate, endDate) {
  return `${startDate} to ${endDate}`;
}

function formatDateTime(value) {
  return new Date(value).toLocaleString();
}

function AdminUserForm({ user, onSubmit, isSubmitting }) {
  const [form, setForm] = useState({
    email: "",
    full_name: "",
    is_admin: false,
  });

  useEffect(() => {
    if (!user) {
      return;
    }

    setForm({
      email: user.email,
      full_name: user.full_name,
      is_admin: user.is_admin,
    });
  }, [user]);

  if (!user) {
    return null;
  }

  function handleChange(event) {
    const { name, value, type, checked } = event.target;
    setForm((current) => ({
      ...current,
      [name]: type === "checkbox" ? checked : value,
    }));
  }

  function handleSubmit(event) {
    event.preventDefault();
    onSubmit(form);
  }

  return (
    <form className="card form-card" onSubmit={handleSubmit}>
      <InputField
        label="Email"
        name="email"
        type="email"
        value={form.email}
        onChange={handleChange}
        required
      />
      <InputField
        label="Full name"
        name="full_name"
        value={form.full_name}
        onChange={handleChange}
        required
      />
      <label className="field checkbox-field">
        <span>Administrator access</span>
        <input
          type="checkbox"
          name="is_admin"
          checked={form.is_admin}
          onChange={handleChange}
        />
      </label>
      <Button type="submit" disabled={isSubmitting}>
        {isSubmitting ? "Saving..." : "Save user"}
      </Button>
    </form>
  );
}

function AdminItineraryItemForm({ item, onSubmit, isSubmitting }) {
  const [form, setForm] = useState({
    title: "",
    place_name: "",
    start_time: "",
    end_time: "",
    estimated_cost: "",
    item_type: "",
    notes: "",
  });

  useEffect(() => {
    if (!item) {
      return;
    }

    setForm({
      title: item.title ?? "",
      place_name: item.place_name ?? "",
      start_time: item.start_time ? item.start_time.slice(0, 5) : "",
      end_time: item.end_time ? item.end_time.slice(0, 5) : "",
      estimated_cost: item.estimated_cost ?? "",
      item_type: item.item_type ?? "",
      notes: item.notes ?? "",
    });
  }, [item]);

  if (!item) {
    return null;
  }

  function handleChange(event) {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  }

  function handleSubmit(event) {
    event.preventDefault();
    onSubmit({
      ...form,
      start_time: form.start_time || null,
      end_time: form.end_time || null,
      estimated_cost: form.estimated_cost === "" ? null : Number(form.estimated_cost),
      item_type: form.item_type || null,
      notes: form.notes || null,
    });
  }

  return (
    <form className="card form-card" onSubmit={handleSubmit}>
      <div className="field-grid">
        <InputField
          label="Title"
          name="title"
          value={form.title}
          onChange={handleChange}
          required
        />
        <InputField
          label="Place name"
          name="place_name"
          value={form.place_name}
          onChange={handleChange}
          required
        />
      </div>
      <div className="field-grid triplet-grid">
        <InputField
          label="Start time"
          name="start_time"
          type="time"
          value={form.start_time}
          onChange={handleChange}
        />
        <InputField
          label="End time"
          name="end_time"
          type="time"
          value={form.end_time}
          onChange={handleChange}
        />
        <InputField
          label="Estimated cost"
          name="estimated_cost"
          type="number"
          min="0"
          step="0.01"
          value={form.estimated_cost}
          onChange={handleChange}
        />
      </div>
      <InputField
        label="Item type"
        name="item_type"
        value={form.item_type}
        onChange={handleChange}
      />
      <InputField
        label="Notes"
        name="notes"
        value={form.notes}
        onChange={handleChange}
        rows={4}
      />
      <Button type="submit" disabled={isSubmitting}>
        {isSubmitting ? "Saving..." : "Save itinerary item"}
      </Button>
    </form>
  );
}

function SummaryCard({ title, value, helper }) {
  return (
    <article className="card summary-tile">
      <span className="eyebrow">{title}</span>
      <h3>{value}</h3>
      <p className="muted-text">{helper}</p>
    </article>
  );
}

function AdminDashboard() {
  const [overview, setOverview] = useState(null);
  const [users, setUsers] = useState([]);
  const [trips, setTrips] = useState([]);
  const [items, setItems] = useState([]);
  const [chatSessions, setChatSessions] = useState([]);
  const [selectedUserId, setSelectedUserId] = useState(null);
  const [selectedTripId, setSelectedTripId] = useState(null);
  const [selectedItemId, setSelectedItemId] = useState(null);
  const [selectedChatSessionId, setSelectedChatSessionId] = useState(null);
  const [chatSessionDetail, setChatSessionDetail] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isSubmittingUser, setIsSubmittingUser] = useState(false);
  const [isSubmittingPreference, setIsSubmittingPreference] = useState(false);
  const [isSubmittingTrip, setIsSubmittingTrip] = useState(false);
  const [isSubmittingItem, setIsSubmittingItem] = useState(false);
  const [error, setError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  const selectedUser = useMemo(
    () => users.find((user) => user.id === selectedUserId) ?? null,
    [users, selectedUserId],
  );
  const selectedTrip = useMemo(
    () => trips.find((trip) => trip.id === selectedTripId) ?? null,
    [trips, selectedTripId],
  );
  const selectedItem = useMemo(
    () => items.find((item) => item.id === selectedItemId) ?? null,
    [items, selectedItemId],
  );

  async function loadAdminData({ showInitialLoader = false } = {}) {
    if (showInitialLoader) {
      setIsLoading(true);
    } else {
      setIsRefreshing(true);
    }

    try {
      const [overviewResponse, usersResponse, tripsResponse, itemsResponse, chatResponse] =
        await Promise.all([
          fetchAdminOverview(),
          fetchAdminUsers(),
          fetchAdminTrips(),
          fetchAdminItineraryItems(),
          fetchAdminChatSessions(),
        ]);

      setOverview(overviewResponse);
      setUsers(usersResponse);
      setTrips(tripsResponse);
      setItems(itemsResponse);
      setChatSessions(chatResponse);
      setError("");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to load the admin dashboard.");
    } finally {
      setIsLoading(false);
      setIsRefreshing(false);
    }
  }

  useEffect(() => {
    loadAdminData({ showInitialLoader: true });
  }, []);

  useEffect(() => {
    async function loadChatDetail() {
      if (!selectedChatSessionId) {
        setChatSessionDetail(null);
        return;
      }

      try {
        const response = await fetchAdminChatSession(selectedChatSessionId);
        setChatSessionDetail(response);
      } catch (requestError) {
        setError(requestError.response?.data?.detail ?? "Failed to load chat session details.");
      }
    }

    loadChatDetail();
  }, [selectedChatSessionId]);

  async function handleUserSubmit(payload) {
    if (!selectedUser) {
      return;
    }

    setError("");
    setSuccessMessage("");
    setIsSubmittingUser(true);

    try {
      await updateAdminUser(selectedUser.id, payload);
      await loadAdminData();
      setSuccessMessage("User details updated.");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to update user.");
    } finally {
      setIsSubmittingUser(false);
    }
  }

  async function handlePreferenceSubmit(payload) {
    if (!selectedUser) {
      return;
    }

    setError("");
    setSuccessMessage("");
    setIsSubmittingPreference(true);

    try {
      await updateAdminUserPreferences(selectedUser.id, payload);
      await loadAdminData();
      setSuccessMessage("User preference profile updated.");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to update preferences.");
    } finally {
      setIsSubmittingPreference(false);
    }
  }

  async function handleDeleteUser(user) {
    const confirmed = window.confirm(`Delete ${user.full_name} and all owned data?`);
    if (!confirmed) {
      return;
    }

    try {
      await deleteAdminUser(user.id);
      if (selectedUserId === user.id) {
        setSelectedUserId(null);
      }
      await loadAdminData();
      setSuccessMessage("User deleted.");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to delete user.");
    }
  }

  async function handleTripSubmit(payload) {
    if (!selectedTrip) {
      return;
    }

    setError("");
    setSuccessMessage("");
    setIsSubmittingTrip(true);

    try {
      await updateAdminTrip(selectedTrip.id, payload);
      await loadAdminData();
      setSuccessMessage("Trip updated.");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to update trip.");
    } finally {
      setIsSubmittingTrip(false);
    }
  }

  async function handleDeleteTrip(trip) {
    const confirmed = window.confirm(`Delete trip "${trip.title}"?`);
    if (!confirmed) {
      return;
    }

    try {
      await deleteAdminTrip(trip.id);
      if (selectedTripId === trip.id) {
        setSelectedTripId(null);
      }
      await loadAdminData();
      setSuccessMessage("Trip deleted.");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to delete trip.");
    }
  }

  async function handleItemSubmit(payload) {
    if (!selectedItem) {
      return;
    }

    setError("");
    setSuccessMessage("");
    setIsSubmittingItem(true);

    try {
      await updateAdminItineraryItem(selectedItem.id, payload);
      await loadAdminData();
      setSuccessMessage("Itinerary item updated.");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to update itinerary item.");
    } finally {
      setIsSubmittingItem(false);
    }
  }

  async function handleDeleteItem(item) {
    const confirmed = window.confirm(`Delete itinerary item "${item.title}"?`);
    if (!confirmed) {
      return;
    }

    try {
      await deleteAdminItineraryItem(item.id);
      if (selectedItemId === item.id) {
        setSelectedItemId(null);
      }
      await loadAdminData();
      setSuccessMessage("Itinerary item deleted.");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to delete itinerary item.");
    }
  }

  async function handleDeleteChatSession(session) {
    const confirmed = window.confirm("Delete this chat session and all stored messages?");
    if (!confirmed) {
      return;
    }

    try {
      await deleteAdminChatSession(session.id);
      if (selectedChatSessionId === session.id) {
        setSelectedChatSessionId(null);
        setChatSessionDetail(null);
      }
      await loadAdminData();
      setSuccessMessage("Chat session deleted.");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to delete chat session.");
    }
  }

  if (isLoading) {
    return <PageState title="Loading admin dashboard" message="Collecting system records..." />;
  }

  if (!overview) {
    return (
      <PageState
        title="Admin dashboard unavailable"
        message={error || "The admin data could not be loaded."}
      />
    );
  }

  return (
    <section className="stack">
      <div className="section-heading">
        <div>
          <span className="eyebrow">Admin</span>
          <h1>System dashboard</h1>
        </div>
        <div className="action-row dashboard-actions">
          <Button variant="secondary" onClick={() => loadAdminData()} disabled={isRefreshing}>
            {isRefreshing ? "Refreshing..." : "Refresh data"}
          </Button>
        </div>
      </div>

      <article className="card">
        <p className="muted-text">
          This admin area manages the persisted thesis modules that currently exist in code:
          users, stored preference profiles, trips, itinerary items, trip-linked accommodation
          selections, and chatbot sessions/messages.
        </p>
      </article>

      {successMessage ? <p className="feedback success-text">{successMessage}</p> : null}
      {error ? <p className="feedback error-text">{error}</p> : null}

      <section className="admin-summary-grid">
        <SummaryCard
          title="Users"
          value={overview.user_count}
          helper={`${overview.admin_user_count} admin account(s)`}
        />
        <SummaryCard
          title="Trips"
          value={overview.trip_count}
          helper={`${overview.accommodation_attached_trip_count} with a selected stay`}
        />
        <SummaryCard
          title="Itinerary Items"
          value={overview.itinerary_item_count}
          helper="Stored day-level planning stops"
        />
        <SummaryCard
          title="Chat Sessions"
          value={overview.chat_session_count}
          helper="Persisted planner assistant conversations"
        />
      </section>

      <section className="admin-panel card">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Users</span>
            <h2>Accounts and preferences</h2>
          </div>
        </div>

        <div className="table-shell">
          <table className="data-table">
            <thead>
              <tr>
                <th>User</th>
                <th>Role</th>
                <th>Trips</th>
                <th>Chat</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {users.map((user) => (
                <tr key={user.id}>
                  <td>
                    <strong>{user.full_name}</strong>
                    <div className="muted-text">{user.email}</div>
                  </td>
                  <td>{user.is_admin ? "Admin" : "User"}</td>
                  <td>{user.trip_count}</td>
                  <td>{user.chat_session_count}</td>
                  <td className="table-actions">
                    <Button variant="secondary" onClick={() => setSelectedUserId(user.id)}>
                      Edit
                    </Button>
                    <Button className="danger-button" onClick={() => handleDeleteUser(user)}>
                      Delete
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {selectedUser ? (
          <div className="admin-detail-grid">
            <AdminUserForm
              key={selectedUser.id}
              user={selectedUser}
              onSubmit={handleUserSubmit}
              isSubmitting={isSubmittingUser}
            />
            <PreferenceForm
              key={`${selectedUser.id}-${selectedUser.preference?.updated_at ?? "pref"}`}
              initialValues={selectedUser.preference}
              onSubmit={handlePreferenceSubmit}
              isSubmitting={isSubmittingPreference}
            />
          </div>
        ) : null}
      </section>

      <section className="admin-panel card">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Trips</span>
            <h2>Stored trip plans</h2>
          </div>
        </div>

        <div className="table-shell">
          <table className="data-table">
            <thead>
              <tr>
                <th>Trip</th>
                <th>Owner</th>
                <th>Plan size</th>
                <th>Accommodation</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {trips.map((trip) => (
                <tr key={trip.id}>
                  <td>
                    <strong>{trip.title}</strong>
                    <div className="muted-text">
                      {trip.destination_city} - {trip.status}
                    </div>
                    <div className="muted-text">{formatDateRange(trip.start_date, trip.end_date)}</div>
                  </td>
                  <td>
                    {trip.user_full_name}
                    <div className="muted-text">{trip.user_email}</div>
                  </td>
                  <td>
                    {trip.trip_day_count} day(s), {trip.itinerary_item_count} item(s)
                    <div className="muted-text">{trip.chat_session_count} chat session(s)</div>
                  </td>
                  <td>{trip.selected_accommodation_name || "Not selected"}</td>
                  <td className="table-actions">
                    <Button variant="secondary" onClick={() => setSelectedTripId(trip.id)}>
                      Edit
                    </Button>
                    <Button className="danger-button" onClick={() => handleDeleteTrip(trip)}>
                      Delete
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {selectedTrip ? (
          <TripForm
            key={selectedTrip.id}
            initialValues={selectedTrip}
            onSubmit={handleTripSubmit}
            isSubmitting={isSubmittingTrip}
            submitLabel="Save trip"
          />
        ) : null}
      </section>

      <section className="admin-panel card">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Itinerary Items</span>
            <h2>Day-level planning records</h2>
          </div>
        </div>

        <div className="table-shell">
          <table className="data-table">
            <thead>
              <tr>
                <th>Item</th>
                <th>Trip</th>
                <th>Day</th>
                <th>Cost</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id}>
                  <td>
                    <strong>{item.title}</strong>
                    <div className="muted-text">{item.place_name}</div>
                    <div className="muted-text">{item.item_type || "Uncategorized"}</div>
                  </td>
                  <td>
                    {item.trip_title}
                    <div className="muted-text">{item.user_email}</div>
                  </td>
                  <td>
                    Day {item.day_number}
                    <div className="muted-text">{item.day_date}</div>
                  </td>
                  <td>{formatCurrency(item.estimated_cost)}</td>
                  <td className="table-actions">
                    <Button variant="secondary" onClick={() => setSelectedItemId(item.id)}>
                      Edit
                    </Button>
                    <Button className="danger-button" onClick={() => handleDeleteItem(item)}>
                      Delete
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {selectedItem ? (
          <AdminItineraryItemForm
            key={selectedItem.id}
            item={selectedItem}
            onSubmit={handleItemSubmit}
            isSubmitting={isSubmittingItem}
          />
        ) : null}
      </section>

      <section className="admin-panel card">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Chat Sessions</span>
            <h2>Stored assistant conversations</h2>
          </div>
        </div>

        <div className="table-shell">
          <table className="data-table">
            <thead>
              <tr>
                <th>Session</th>
                <th>Trip</th>
                <th>Messages</th>
                <th>Updated</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {chatSessions.map((session) => (
                <tr key={session.id}>
                  <td>
                    <strong>{session.user_full_name}</strong>
                    <div className="muted-text">{session.user_email}</div>
                  </td>
                  <td>
                    {session.trip_title || "General planning chat"}
                    <div className="muted-text">{session.last_message_preview || "No messages yet"}</div>
                  </td>
                  <td>{session.message_count}</td>
                  <td>{formatDateTime(session.updated_at)}</td>
                  <td className="table-actions">
                    <Button variant="secondary" onClick={() => setSelectedChatSessionId(session.id)}>
                      View
                    </Button>
                    <Button className="danger-button" onClick={() => handleDeleteChatSession(session)}>
                      Delete
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {chatSessionDetail ? (
          <article className="card admin-chat-detail">
            <div className="section-heading">
              <div>
                <span className="eyebrow">Conversation</span>
                <h3>{chatSessionDetail.trip_title || "General planner session"}</h3>
              </div>
            </div>
            <p className="muted-text">
              {chatSessionDetail.user_full_name} - {chatSessionDetail.user_email}
            </p>
            <div className="admin-chat-log">
              {chatSessionDetail.messages.map((message) => (
                <article
                  key={message.id}
                  className={`chat-message chat-message-${message.sender_type}`}
                >
                  <div className="chat-message-header">
                    <strong>{message.sender_type === "assistant" ? "Assistant" : "User"}</strong>
                    <span className="muted-text">{formatDateTime(message.created_at)}</span>
                  </div>
                  <p>{message.content}</p>
                </article>
              ))}
            </div>
          </article>
        ) : null}
      </section>
    </section>
  );
}

export default AdminDashboard;
