import { useState } from "react";

import Button from "../common/Button";
import InputField from "../common/InputField";

function buildInitialState(initialValues) {
  return {
    budget_min: initialValues?.budget_min ?? "",
    budget_max: initialValues?.budget_max ?? "",
    interests: initialValues?.interests ?? "",
    travel_style: initialValues?.travel_style ?? "",
    pace: initialValues?.pace ?? "",
    transport_preference: initialValues?.transport_preference ?? "",
    food_preference: initialValues?.food_preference ?? "",
    indoor_outdoor_preference: initialValues?.indoor_outdoor_preference ?? "",
  };
}

function PreferenceForm({ initialValues, onSubmit, isSubmitting }) {
  const [form, setForm] = useState(() => buildInitialState(initialValues));

  function handleChange(event) {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  }

  function handleSubmit(event) {
    event.preventDefault();
    onSubmit({
      ...form,
      budget_min: form.budget_min === "" ? null : Number(form.budget_min),
      budget_max: form.budget_max === "" ? null : Number(form.budget_max),
    });
  }

  return (
    <form className="card form-card" onSubmit={handleSubmit}>
      <div className="field-grid">
        <InputField
          label="Minimum budget"
          name="budget_min"
          type="number"
          min="0"
          step="0.01"
          value={form.budget_min}
          onChange={handleChange}
        />
        <InputField
          label="Maximum budget"
          name="budget_max"
          type="number"
          min="0"
          step="0.01"
          value={form.budget_max}
          onChange={handleChange}
        />
      </div>

      <InputField
        label="Interests"
        name="interests"
        value={form.interests}
        onChange={handleChange}
        rows={4}
        placeholder="Museums, food, architecture, nightlife, parks..."
      />

      <div className="field-grid">
        <label className="field">
          <span>Travel style</span>
          <select name="travel_style" value={form.travel_style} onChange={handleChange}>
            <option value="">Select a style</option>
            <option value="relaxed">Relaxed</option>
            <option value="balanced">Balanced</option>
            <option value="adventurous">Adventurous</option>
            <option value="cultural">Cultural</option>
          </select>
        </label>

        <label className="field">
          <span>Pace</span>
          <select name="pace" value={form.pace} onChange={handleChange}>
            <option value="">Select a pace</option>
            <option value="slow">Slow</option>
            <option value="moderate">Moderate</option>
            <option value="fast">Fast</option>
          </select>
        </label>
      </div>

      <div className="field-grid">
        <label className="field">
          <span>Transport preference</span>
          <select
            name="transport_preference"
            value={form.transport_preference}
            onChange={handleChange}
          >
            <option value="">Select a transport type</option>
            <option value="walking">Walking</option>
            <option value="public_transport">Public transport</option>
            <option value="car">Car</option>
            <option value="mixed">Mixed</option>
          </select>
        </label>

        <label className="field">
          <span>Indoor or outdoor preference</span>
          <select
            name="indoor_outdoor_preference"
            value={form.indoor_outdoor_preference}
            onChange={handleChange}
          >
            <option value="">Select a preference</option>
            <option value="indoor">Mostly indoor</option>
            <option value="balanced">Balanced</option>
            <option value="outdoor">Mostly outdoor</option>
          </select>
        </label>
      </div>

      <InputField
        label="Food preference"
        name="food_preference"
        value={form.food_preference}
        onChange={handleChange}
        placeholder="Local cuisine, vegetarian, casual dining..."
      />

      <Button type="submit" disabled={isSubmitting}>
        {isSubmitting ? "Saving..." : "Save preferences"}
      </Button>
    </form>
  );
}

export default PreferenceForm;
