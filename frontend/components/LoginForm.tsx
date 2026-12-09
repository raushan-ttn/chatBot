"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { login, type Team } from "../lib/api";

const TEAMS: Team[] = ["general", "hr", "finance"];

export function LoginForm() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [team, setTeam] = useState<Team>("general");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError("");
    const response = await login(email, team);
    setPending(false);
    if (!response.ok) {
      setError("Enter a valid email and team.");
      return;
    }
    router.push("/chat");
    router.refresh();
  }

  return (
    <form onSubmit={onSubmit}>
      <label>
        <span>Email</span>
        <input
          type="email"
          autoComplete="username"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          required
        />
      </label>
      <label>
        <span>Team</span>
        <select value={team} onChange={(event) => setTeam(event.target.value as Team)}>
          {TEAMS.map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
      </label>
      <p className="form-error">{error}</p>
      <button type="submit" disabled={pending}>
        {pending ? "Signing in…" : "Continue"}
      </button>
    </form>
  );
}
