import { Router } from "express";
import { writeAudit } from "../middleware/audit";
import { COOKIE } from "../middleware/auth";
import { isTeam, readToken, signToken } from "../tokens";

export const loginRouter = Router();

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const cookieOptions = {
  httpOnly: true,
  sameSite: "lax" as const,
  secure: false,
  path: "/",
  maxAge: 8 * 60 * 60 * 1000,
};

loginRouter.post("/login", async (req, res) => {
  const email = typeof req.body?.email === "string" ? req.body.email.trim() : "";
  const team = typeof req.body?.team === "string" ? req.body.team.trim() : "";
  if (!EMAIL.test(email) || !isTeam(team)) {
    await writeAudit({
      email: EMAIL.test(email) ? email : "",
      team: "",
      name: "POST /login",
      query: "",
      outcome: "rejected",
    });
    res.status(400).json({ error: "invalid_login" });
    return;
  }
  const token = signToken({ email, team });
  res.cookie(COOKIE, token, cookieOptions);
  await writeAudit({
    email,
    team,
    name: "POST /login",
    query: "",
    outcome: "signed_in",
  });
  res.json({ email, team });
});

loginRouter.post("/logout", async (req, res) => {
  const token = req.cookies?.[COOKIE];
  const user = typeof token === "string" ? readToken(token) : null;
  const email = user?.email || "";
  const team = user?.team || "";
  res.clearCookie(COOKIE, { httpOnly: true, sameSite: "lax", secure: false, path: "/" });
  await writeAudit({
    email,
    team,
    name: "POST /logout",
    query: "",
    outcome: "signed_out",
  });
  res.json({ ok: true });
});
