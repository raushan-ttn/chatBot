import { Router } from "express";
import { ask } from "../clients/ai";
import { writeAudit } from "../middleware/audit";
import { requireAuth } from "../middleware/auth";

export const askRouter = Router();

askRouter.post("/ask", requireAuth, async (req, res) => {
  const user = req.user!;
  const question = typeof req.body?.question === "string" ? req.body.question.trim() : "";
  if (!question) {
    res.status(400).json({ error: "question_required" });
    return;
  }
  try {
    const result = await ask(question, user.team);
    await writeAudit({
      email: user.email,
      team: user.team,
      name: "POST /ask",
      query: question,
      outcome: result.refused ? "refused" : "answered",
    });
    res.json(result);
  } catch {
    await writeAudit({
      email: user.email,
      team: user.team,
      name: "POST /ask",
      query: question,
      outcome: "error",
    });
    res.status(502).json({ error: "ai_unavailable" });
  }
});
