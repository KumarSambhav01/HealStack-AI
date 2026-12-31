"use client";

import { useState } from "react";
import { useAction } from "@/hooks/useAction";

interface Props {
  name?: string;
  url?: string;
  label: string;
  onSave: (name: string, url: string) => Promise<unknown>;
}

export function BackendForm({ name: oldName = "", url: oldUrl = "", label, onSave }: Props) {
  const [name, setName] = useState(oldName);
  const [url, setUrl] = useState(oldUrl);
  const { busy, error, run } = useAction();

  return (
    <form
      className="backend-form"
      onSubmit={(event) => {
        event.preventDefault();
        run(async () => {
          await onSave(name, url);
          setName(oldName && name);
          setUrl(oldUrl && url);
        });
      }}
    >
      <label>
        Name
        <input value={name} onChange={(e) => setName(e.target.value)} maxLength={60} placeholder="Shop API" required />
      </label>
      <label>
        Address
        <input
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          maxLength={500}
          inputMode="url"
          autoCapitalize="none"
          spellCheck={false}
          placeholder="https://api.example.com/health"
          required
        />
      </label>
      <button type="submit" className="primary" disabled={busy}>{label}</button>
      {error && <p className="form-error" role="alert">{error}</p>}
    </form>
  );
}
