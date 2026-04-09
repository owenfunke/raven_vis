import { ChangeEvent, FormEvent, useState } from "react";

import { generateRetrosynthesis } from "./api";
import ReactionFlow from "./components/ReactionFlow";
import type { RetrosynthesisResponse } from "./types";

export default function App() {
  const [prompt, setPrompt] = useState("Plan out water synthesis");
  const [submittedPrompt, setSubmittedPrompt] = useState("Plan out water synthesis");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<RetrosynthesisResponse | null>(null);

  function onPromptChange(event: ChangeEvent<HTMLInputElement>) {
    setPrompt(event.target.value);
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setLoading(true);
    setError(null);

    try {
      const response = await generateRetrosynthesis({
        message: prompt,
        max_steps: 6,
      });
      setResult(response);
      setSubmittedPrompt(prompt);
    } catch (submitError) {
      const message = submitError instanceof Error ? submitError.message : "Unknown error";
      setError(message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="page-shell">
      <header className="hero">
        <div className="brand-mark" aria-hidden="true" />
        <h1>RAVEN</h1>
      </header>

      <section className="prompt-block">
        <h2>What would you like to generate?</h2>
        <p>{submittedPrompt}</p>
      </section>

      <form className="chat-bar" onSubmit={onSubmit}>
        <label className="sr-only" htmlFor="chatPrompt">
          Retrosynthesis prompt
        </label>
        <input
          id="chatPrompt"
          value={prompt}
          onChange={onPromptChange}
          placeholder="Plan out aspirin synthesis"
          required
        />
        <button type="submit" disabled={loading}>
          {loading ? "Generating..." : "Generate"}
        </button>
      </form>

      {error ? <p className="status-error">{error}</p> : null}

      <ReactionFlow
        molecule={result?.molecule ?? "Molecule"}
        steps={result?.steps ?? []}
      />
    </main>
  );
}
