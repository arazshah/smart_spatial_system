import { useState } from "react";
import { getWeights, reloadWeights, saveWeights, hostAllows } from "../api/client";

export default function WeightsPanel() {
  const [weights, setWeights] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function run(action) {
    setLoading(true);
    setError("");

    try {
      const payload = await action();
      setWeights(payload);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="card">
      <div className="card-header">
        <h2>Router weights</h2>
        <span className="badge">Admin MVP</span>
      </div>

      <div className="button-row">
        <button disabled={loading || !hostAllows("weights.read")} onClick={() => run(getWeights)}>
          Get weights
        </button>

        <button disabled={loading || !hostAllows("weights.write")} onClick={() => run(saveWeights)}>
          Save weights
        </button>

        <button disabled={loading || !hostAllows("weights.write")} onClick={() => run(reloadWeights)}>
          Reload
        </button>
      </div>

      {error && <div className="alert error">{error}</div>}

      {weights && (
        <pre dir="ltr" className="json-box">
          {JSON.stringify(weights, null, 2)}
        </pre>
      )}
    </section>
  );
}
