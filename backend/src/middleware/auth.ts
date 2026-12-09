import type { NextFunction, Request, Response } from "express";
import { readToken } from "../tokens";

export const COOKIE = "kb_token";

export function requireAuth(req: Request, res: Response, next: NextFunction): void {
  const token = req.cookies?.[COOKIE];
  const user = typeof token === "string" ? readToken(token) : null;
  if (!user) {
    res.status(401).json({ error: "unauthorized" });
    return;
  }
  req.user = user;
  next();
}
