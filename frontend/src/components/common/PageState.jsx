function PageState({ title, message }) {
  return (
    <section className="card centered-card">
      <h2>{title}</h2>
      <p>{message}</p>
    </section>
  );
}

export default PageState;
