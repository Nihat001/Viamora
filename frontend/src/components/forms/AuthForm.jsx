import { useState } from "react";

import Button from "../common/Button";
import InputField from "../common/InputField";

const initialRegisterState = {
  full_name: "",
  email: "",
  password: "",
};

const initialLoginState = {
  email: "",
  password: "",
};

function AuthForm({ mode = "login", onSubmit, isSubmitting }) {
  const [form, setForm] = useState(mode === "register" ? initialRegisterState : initialLoginState);

  function handleChange(event) {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  }

  function handleSubmit(event) {
    event.preventDefault();
    onSubmit(form);
  }

  return (
    <form className="card form-card" onSubmit={handleSubmit}>
      <h1>{mode === "register" ? "Create account" : "Log in"}</h1>
      <p className="muted-text">
        {mode === "register"
          ? "Create a Viamora account to start saving and managing trips."
          : "Access your saved trips and continue planning."}
      </p>

      {mode === "register" ? (
        <InputField
          label="Full name"
          name="full_name"
          value={form.full_name}
          onChange={handleChange}
          required
        />
      ) : null}

      <InputField
        label="Email"
        name="email"
        type="email"
        value={form.email}
        onChange={handleChange}
        required
      />
      <InputField
        label="Password"
        name="password"
        type="password"
        value={form.password}
        onChange={handleChange}
        required
      />

      <Button type="submit" disabled={isSubmitting}>
        {isSubmitting
          ? "Please wait..."
          : mode === "register"
            ? "Create account"
            : "Log in"}
      </Button>
    </form>
  );
}

export default AuthForm;
