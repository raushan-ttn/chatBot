import { Pool } from "pg";

const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
});

export async function writeAudit(input: {
  email: string;
  team: string;
  name: string;
  query: string;
  outcome: string;
}): Promise<void> {
  const query = input.query.slice(0, 2000);
  try {
    await pool.query(
      `INSERT INTO audit_events (email, team, source, name, query, outcome)
       VALUES ($1, $2, 'http', $3, $4, $5)`,
      [input.email, input.team, input.name, query, input.outcome],
    );
  } catch (error) {
    const message = error instanceof Error ? error.message : "audit failed";
    console.error(`audit_failed ${message}`);
  }
}
