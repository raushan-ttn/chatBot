import jwt from "jsonwebtoken";
import { TEAMS, type AuthUser, type Team } from "./types";

const EIGHT_HOURS = "8h";

export function jwtSecret(): string {
  const secret = process.env.JWT_SECRET || "";
  if (!secret) {
    throw new Error("JWT_SECRET is not set");
  }
  return secret;
}

export function isTeam(value: string): value is Team {
  return (TEAMS as readonly string[]).includes(value);
}

export function signToken(user: AuthUser): string {
  return jwt.sign({ email: user.email, team: user.team }, jwtSecret(), { expiresIn: EIGHT_HOURS });
}

export function readToken(token: string): AuthUser | null {
  try {
    const payload = jwt.verify(token, jwtSecret());
    if (typeof payload === "string" || !payload || typeof payload !== "object") {
      return null;
    }
    const email = typeof payload.email === "string" ? payload.email : "";
    const team = typeof payload.team === "string" ? payload.team : "";
    if (!email || !isTeam(team)) {
      return null;
    }
    return { email, team };
  } catch {
    return null;
  }
}
