import { useState } from "react";

export default function ProjectPanel({ onCreateProject, loading }) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    if (!name.trim()) {
      setError("A project name is required.");
      return;
    }

    try {
      await onCreateProject({
        name: name.trim(),
        description: description.trim(),
        metadata: {
          source: "frontend-project-panel",
        },
      });

      setName("");
      setDescription("");
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <section className="panel-card">
      <div className="panel-card-header">
        <div>
          <h2>Create project</h2>
          <p>Create a project to organize uploads, queries and outputs.</p>
        </div>
      </div>

      <form className="form" onSubmit={handleSubmit}>
        <label>
          Project name
          <input
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="For example: Vegetation Monitoring - Region A"
          />
        </label>

        <label>
          Description
          <textarea
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            rows={3}
            placeholder="A short description of the project goal"
          />
        </label>

        {error && <div className="alert error">{error}</div>}

        <button type="submit" disabled={loading}>
          {loading ? "Creating…" : "Create project"}
        </button>
      </form>
    </section>
  );
}
