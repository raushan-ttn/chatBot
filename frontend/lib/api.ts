export type Team = "general" | "hr" | "finance";

export type Citation = {
  doc_id: string;
  title: string;
  section_id: string;
  section_title: string;
  version: string;
  updated_at: string;
};

export type AskResult = {
  answer: string;
  citations: Citation[];
  refused: boolean;
};

export type Source = {
  doc_id: string;
  title: string;
  version: string;
  updated_at: string;
};

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:5000";

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  return fetch(`${API_URL}${path}`, {
    ...init,
    credentials: "include",
    headers: {
      "content-type": "application/json",
      ...(init.headers || {}),
    },
  });
}

export async function login(email: string, team: Team): Promise<Response> {
  return request("/login", {
    method: "POST",
    body: JSON.stringify({ email, team }),
  });
}

export async function logout(): Promise<Response> {
  return request("/logout", { method: "POST", body: "{}" });
}

export async function me(): Promise<Response> {
  return request("/me");
}

export async function ask(question: string): Promise<Response> {
  return request("/ask", {
    method: "POST",
    body: JSON.stringify({ question }),
  });
}

export async function listSources(): Promise<Response> {
  return request("/sources");
}
