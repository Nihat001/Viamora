import { useEffect, useState } from "react";

import { searchPlaces } from "../../api/placesApi";
import Button from "../common/Button";
import InputField from "../common/InputField";
import PlaceSearchPanel from "../common/PlaceSearchPanel";

const itemTypeOptions = [
  { value: "", label: "Select type" },
  { value: "sightseeing", label: "Sightseeing" },
  { value: "meal", label: "Meal" },
  { value: "transport", label: "Transport" },
  { value: "activity", label: "Activity" },
  { value: "other", label: "Other" },
];

function buildInitialState(initialValues) {
  return {
    title: initialValues?.title ?? "",
    place_name: initialValues?.place_name ?? "",
    start_time: initialValues?.start_time ? initialValues.start_time.slice(0, 5) : "",
    end_time: initialValues?.end_time ? initialValues.end_time.slice(0, 5) : "",
    estimated_cost: initialValues?.estimated_cost ?? "",
    item_type: initialValues?.item_type ?? "",
    notes: initialValues?.notes ?? "",
  };
}

function buildSelectedPlace(initialValues) {
  if (!initialValues?.external_place_id) {
    return null;
  }

  return {
    external_place_id: initialValues.external_place_id,
    name: initialValues.place_name,
    formatted_address: initialValues.formatted_address,
    latitude: initialValues.latitude,
    longitude: initialValues.longitude,
    primary_type: initialValues.primary_type,
    types: initialValues.place_types ?? [],
    rating: initialValues.place_rating,
    google_maps_uri: initialValues.google_maps_uri,
  };
}

function ItineraryItemForm({
  initialValues,
  onSubmit,
  onCancel,
  isSubmitting,
  submitLabel = "Save item",
  forcedSelectedPlace = null,
}) {
  const [form, setForm] = useState(() => buildInitialState(initialValues));
  const [selectedPlace, setSelectedPlace] = useState(() => buildSelectedPlace(initialValues));
  const [clearAttachedPlace, setClearAttachedPlace] = useState(false);

  useEffect(() => {
    if (!forcedSelectedPlace) {
      return;
    }

    setSelectedPlace(forcedSelectedPlace);
    setClearAttachedPlace(false);
    setForm((current) => ({
      ...current,
      place_name: forcedSelectedPlace.name ?? current.place_name,
      title: current.title || forcedSelectedPlace.name || "",
    }));
  }, [forcedSelectedPlace]);

  function handleChange(event) {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  }

  function handleSelectPlace(place) {
    setSelectedPlace(place);
    setClearAttachedPlace(false);
    setForm((current) => ({
      ...current,
      place_name: place.name,
      title: current.title || place.name,
    }));
  }

  function handleClearSelectedPlace() {
    setSelectedPlace(null);
    setClearAttachedPlace(Boolean(initialValues?.external_place_id));
  }

  function handleSubmit(event) {
    event.preventDefault();
    onSubmit({
      ...form,
      start_time: form.start_time || null,
      end_time: form.end_time || null,
      estimated_cost: form.estimated_cost === "" ? null : Number(form.estimated_cost),
      item_type: form.item_type || null,
      selected_place_external_id: selectedPlace?.external_place_id ?? null,
      clear_attached_place: clearAttachedPlace,
    });
  }

  return (
    <form className="subtle-form" onSubmit={handleSubmit}>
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

      {selectedPlace ? (
        <div className="selected-place-banner">
          <div>
            <strong>{selectedPlace.name}</strong>
            <p className="muted-text">
              {selectedPlace.formatted_address || "Selected real place"}
            </p>
          </div>
          <Button type="button" variant="secondary" onClick={handleClearSelectedPlace}>
            Clear selection
          </Button>
        </div>
      ) : null}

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

      <label className="field">
        <span>Item type</span>
        <select name="item_type" value={form.item_type} onChange={handleChange}>
          {itemTypeOptions.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </label>

      <InputField
        label="Notes"
        name="notes"
        value={form.notes}
        onChange={handleChange}
        rows={3}
        placeholder="Optional planning notes."
      />

      <PlaceSearchPanel
        title="Search real places"
        helperText="Use Google Places search to attach a real destination, attraction, or venue."
        onSearch={({ q, type }) => searchPlaces({ q, type })}
        onSelect={handleSelectPlace}
        selectedPlaceId={selectedPlace?.external_place_id}
        selectionButtonLabel="Use this place"
        emptyMessage="No matching places found."
      />

      <div className="action-row compact-row">
        <Button type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Saving..." : submitLabel}
        </Button>
        {onCancel ? (
          <Button type="button" variant="secondary" onClick={onCancel}>
            Cancel
          </Button>
        ) : null}
      </div>
    </form>
  );
}

export default ItineraryItemForm;
