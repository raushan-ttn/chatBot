"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ask, listSources, logout, me, type AskResult, type Source } from "../lib/api";
import { CitationList } from "./CitationList";
import { SourceList } from "./SourceList";

type Turn =
  | { role: "user"; text: string }
  | { role: "assistant"; result: AskResult }
  | { role: "failure"; text: string };

export function ChatPanel() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [team, setTeam] = useState("");
  const [sources, setSources] = useState<Source[]>([]);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [question, setQuestion] = useState("");
  const [pending, setPending] = useState(false);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      const profile = await me();
      if (profile.status === 401) {
        router.replace("/login");
        return;
      }
      if (!profile.ok) {
        return;
      }
      const body = (await profile.json()) as { email: string; team: string };
      if (cancelled) {
        return;
      }
      setEmail(body.email);
      setTeam(body.team);
      const listed = await listSources();
      if (listed.status === 401) {
        router.replace("/login");
        return;
      }
      if (!listed.ok) {
        return;
      }
      const payload = (await listed.json()) as { sources: Source[] };
      if (!cancelled) {
        setSources(payload.sources || []);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [router]);

  async function onLogout() {
    await logout();
    router.replace("/login");
    router.refresh();
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const text = question.trim();
    if (!text || pending) {
      return;
    }
    setQuestion("");
    setPending(true);
    setTurns((current) => [...current, { role: "user", text }]);
    const response = await ask(text);
    setPending(false);
    if (response.status === 401) {
      router.replace("/login");
      return;
    }
    if (!response.ok) {
      setTurns((current) => [...current, { role: "failure", text: "The assistant could not answer just now." }]);
      return;
    }
    const result = (await response.json()) as AskResult;
    if (!result.refused && (!result.citations || result.citations.length === 0)) {
      setTurns((current) => [
        ...current,
        { role: "failure", text: "The assistant did not cite a source, so this answer was withheld." },
      ]);
      return;
    }
    setTurns((current) => [...current, { role: "assistant", result }]);
  }

  return (
    <div className="chat-shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">Company knowledge</p>
          <h1>Ask</h1>
        </div>
        <div className="who">
          {email} · {team}
        </div>
        <button className="ghost" type="button" onClick={onLogout}>
          Log out
        </button>
      </header>
      <div className="workspace">
        <SourceList sources={sources} />
        <section className="thread">
          <div className="messages">
            {turns.length === 0 ? (
              <p className="empty">Ask about a policy, the handbook, a runbook, or a finance guideline.</p>
            ) : null}
            {turns.map((turn, index) => {
              if (turn.role === "user") {
                return (
                  <article className="bubble mine" key={index}>
                    <p>{turn.text}</p>
                  </article>
                );
              }
              if (turn.role === "failure") {
                return (
                  <article className="bubble" key={index}>
                    <p className="failure">{turn.text}</p>
                  </article>
                );
              }
              return (
                <article className="bubble" key={index}>
                  <p>{turn.result.refused ? "I don't know" : turn.result.answer}</p>
                  {turn.result.refused ? null : <CitationList citations={turn.result.citations} />}
                </article>
              );
            })}
          </div>
          <form className="composer" onSubmit={onSubmit}>
            <input
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder="Ask a question"
              aria-label="Question"
            />
            <button type="submit" disabled={pending}>
              {pending ? "Looking…" : "Ask"}
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}
