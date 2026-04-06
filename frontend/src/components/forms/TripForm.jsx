import { useState } from "react";

import Button from "../common/Button";
import InputField from "../common/InputField";

const statusOptions = [
  { value: "draft", label: "Draft" },
  { value: "planned", label: "Planned" },
  { value: "completed", label: "Completed" },
];

function buildInitialState(initialValues) {
  return {
    title: initialValues?.title ?? "",
    destination_city: initialValues?.destination_city ?? "",
    start_date: initialValues?.start_date ?? "",
    end_date: initialValues?.end_date ?? "",
    total_budget: initialValues?.total_budget ?? "",
    notes: initialValues?.notes ?? "",
    status: initialValues?.status ?? "draft",
  };
}

function TripForm({ initialValues, onSubmit, isSubmitting, submitLabel = "Save trip" }) {
  const [form, setForm] = useState(() => buildInitialState(initialValues));

  function handleChange(event) {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  }

  function handleSubmit(event) {
    event.preventDefault();

    onSubmit({
      ...form,
      total_budget: form.total_budget === "" ? null : Number(form.total_budget),
    });
  }

  return (
    <form className="card form-card" onSubmit={handleSubmit}>
      <InputField
        label="Trip title"
        name="title"
        value={form.title}
        onChange={handleChange}
        required
      />
      <InputField
        label="Destination city"
        name="destination_city"
        value={form.destination_city}
        onChange={handleChange}
        required
      />
      <div className="field-grid">
        <InputField
          label="Start date"
          name="start_date"
          type="date"
          value={form.start_date}
          onChange={handleChange}
          required
        />
        <InputField
          label="End date"
          name="end_date"
          type="date"
          value={form.end_date}
          onChange={handleChange}
          required
        />
      </div>
      <div className="field-grid">
        <InputField
          label="Budget"
          name="total_budget"
          type="number"
          min="0"
          step="0.01"
          value={form.total_budget}
          onChange={handleChange}
        />
        <label className="field">
          <span>Status</span>
          <select name="status" value={form.status} onChange={handleChange}>
            {statusOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
      </div>
      <InputField
        label="Notes"
        name="notes"
        value={form.notes}
        onChange={handleChange}
        rows={5}
        placeholder="Useful reminders, goals, or planning notes."
      />
      <Button type="submit" disabled={isSubmitting}>
        {isSubmitting ? "Saving..." : submitLabel}
      </Button>
    </form>
  );
}

export default TripForm;
