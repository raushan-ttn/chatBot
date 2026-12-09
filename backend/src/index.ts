import "./env";
import cookieParser from "cookie-parser";
import cors from "cors";
import express from "express";
import { askRouter } from "./routes/ask";
import { healthRouter } from "./routes/health";
import { loginRouter } from "./routes/login";
import { sourcesRouter } from "./routes/sources";
import { jwtSecret } from "./tokens";

const app = express();
const origin = process.env.FRONTEND_ORIGIN || "http://localhost:3000";

app.use(
  cors({
    origin,
    credentials: true,
  }),
);
app.use(express.json());
app.use(cookieParser());
app.use(healthRouter);
app.use(loginRouter);
app.use(askRouter);
app.use(sourcesRouter);

const port = Number(process.env.PORT || 5000);

export function start(): void {
  jwtSecret();
  app.listen(port, () => {
    console.log(`backend listening on ${port}`);
  });
}

if (require.main === module) {
  start();
}

export { app };
