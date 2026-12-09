import { Router } from "express";
import { getSection, listSources } from "../clients/ai";
import { writeAudit } from "../middleware/audit";
import { requireAuth } from "../middleware/auth";

export const sourcesRouter = Router();

sourcesRouter.get("/me", requireAuth, (req, res) => {
  res.json({ email: req.user!.email, team: req.user!.team });
});

sourcesRouter.get("/sources", requireAuth, async (req, res) => {
  const user = req.user!;
  try {
    const result = await listSources(user.team);
    await writeAudit({
      email: user.email,
      team: user.team,
      name: "GET /sources",
      query: "",
      outcome: "answered",
    });
    res.json(result);
  } catch {
    await writeAudit({
      email: user.email,
      team: user.team,
      name: "GET /sources",
      query: "",
      outcome: "error",
    });
    res.status(502).json({ error: "ai_unavailable" });
  }
});

sourcesRouter.get("/sources/:docId/sections/:sectionId", requireAuth, async (req, res) => {
  const user = req.user!;
  const docId = req.params.docId;
  const sectionId = req.params.sectionId;
  try {
    const result = await getSection(docId, sectionId, user.team);
    const missing = result.status === 404;
    await writeAudit({
      email: user.email,
      team: user.team,
      name: "GET /sources/:docId/sections/:sectionId",
      query: `${docId}/${sectionId}`,
      outcome: missing ? "not_found" : "answered",
    });
    res.status(missing ? 404 : 200).json(missing ? { error: "not_found" } : result.body);
  } catch {
    await writeAudit({
      email: user.email,
      team: user.team,
      name: "GET /sources/:docId/sections/:sectionId",
      query: `${docId}/${sectionId}`,
      outcome: "error",
    });
    res.status(502).json({ error: "ai_unavailable" });
  }
});
