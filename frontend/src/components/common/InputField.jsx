function InputField({
  label,
  name,
  type = "text",
  value,
  onChange,
  placeholder,
  required = false,
  min,
  step,
  rows,
}) {
  const sharedProps = {
    id: name,
    name,
    value,
    onChange,
    placeholder,
    required,
    min,
    step,
  };

  return (
    <label className="field">
      <span>{label}</span>
      {rows ? <textarea {...sharedProps} rows={rows} /> : <input {...sharedProps} type={type} />}
    </label>
  );
}

export default InputField;
