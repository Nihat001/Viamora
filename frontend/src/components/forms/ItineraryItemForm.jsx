import { useState } from "react";

import Button from "../common/Button";
import InputField from "../common/InputField";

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

function ItineraryItemForm({
  initialValues,
  onSubmit,
  onCancel,
  isSubmitting,
  submitLabel = "Save item",
}) {
  const [form, setForm] = useState(() => buildInitialState(initialValues));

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
