function Button({ children, className = "", variant = "primary", ...props }) {
  return (
    <button
      {...props}
      className={`button ${variant === "secondary" ? "button-secondary" : ""} ${className}`.trim()}
    >
      {children}
    </button>
  );
}

export default Button;
