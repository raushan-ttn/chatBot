import { config } from "dotenv";
import { resolve } from "node:path";

/** Repo-root `.env` (Compose and local `npm start` from `backend/`). */
config({ path: resolve(__dirname, "../../.env") });