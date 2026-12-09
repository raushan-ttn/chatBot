import type { AskResponse } from "../types";

function baseUrl(): string {
  return (process.env.AI_INTERNAL_URL || "http://ai:8081").replace(/\/$/, "");
}

function internalHeaders(team: string): Record<string, string> {
  const headers: Record<string, string> = {
    "content-type": "application/json",
    "X-Knowledge-Team": team,
  };
  const token = process.env.INTERNAL_SERVICE_TOKEN?.trim();
  if (token) {
    headers.authorization = `Bearer ${token}`;
  }
  return headers;
}

async function readJson(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) {
    return {};
  }
  return JSON.parse(text) as unknown;
}

export async function ask(question: string, team: string): Promise<AskResponse> {
  const response = await fetch(`${baseUrl()}/internal/ask`, {
    method: "POST",
    headers: internalHeaders(team),
    body: JSON.stringify({ question }),
  });
  if (!response.ok) {
    throw new Error(`AI ask failed with ${response.status}`);
  }
  const body = (await readJson(response)) as AskResponse;
  return {
    answer: body.answer,
    citations: Array.isArray(body.citations) ? body.citations : [],
    refused: Boolean(body.refused),
  };
}

export async function listSources(team: string): Promise<{ sources: unknown[] }> {
  const headers = internalHeaders(team);
  delete headers["content-type"];
  const response = await fetch(`${baseUrl()}/internal/sources`, { headers });
  if (!response.ok) {
    throw new Error(`AI sources failed with ${response.status}`);
  }
  const body = (await readJson(response)) as { sources?: unknown[] };
  return { sources: body.sources || [] };
}

export async function getSection(docId: string, sectionId: string, team: string): Promise<{ status: number; body: unknown }> {
  const params = new URLSearchParams({ doc_id: docId, section_id: sectionId });
  const headers = internalHeaders(team);
  delete headers["content-type"];
  const response = await fetch(`${baseUrl()}/internal/sections?${params.toString()}`, { headers });
  const body = await readJson(response);
  return { status: response.status, body };
}
