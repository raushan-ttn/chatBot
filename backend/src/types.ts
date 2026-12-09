export const TEAMS = ["general", "hr", "finance"] as const;
export type Team = (typeof TEAMS)[number];

export type AuthUser = {
  email: string;
  team: Team;
};

declare global {
  namespace Express {
    interface Request {
      user?: AuthUser;
    }
  }
}

export type Citation = {
  doc_id: string;
  title: string;
  section_id: string;
  section_title: string;
  version: string;
  updated_at: string;
};

export type AskResponse = {
  answer: string;
  citations: Citation[];
  refused: boolean;
};
