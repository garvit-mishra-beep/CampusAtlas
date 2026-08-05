import { z } from "zod";

/**
 * Public runtime configuration. Only `NEXT_PUBLIC_*` values are readable in the
 * browser — never put secrets here (they would be shipped to the client). The
 * schema fails fast at module load if a required value is malformed.
 */
const schema = z.object({
  apiBaseUrl: z.string().url().default("http://localhost:8000"),
  appName: z.string().default("CampusAtlas"),
  environment: z.enum(["development", "staging", "production"]).default("development"),
  // Optional client-telemetry sink. When unset, the frontend does NOT invent an
  // endpoint — it reports to the console in dev and no-ops otherwise.
  telemetryUrl: z.string().url().optional(),
});

function read(): z.infer<typeof schema> {
  const parsed = schema.safeParse({
    apiBaseUrl: process.env.NEXT_PUBLIC_API_BASE_URL,
    appName: process.env.NEXT_PUBLIC_APP_NAME,
    environment: process.env.NEXT_PUBLIC_ENV,
    telemetryUrl: process.env.NEXT_PUBLIC_TELEMETRY_URL,
  });
  if (!parsed.success) {
    // Surface a clear, actionable message rather than a cryptic runtime crash.
    throw new Error(`Invalid public environment configuration: ${parsed.error.message}`);
  }
  return parsed.data;
}

export const env = read();

export const API_BASE_URL = env.apiBaseUrl;
export const API_V1_BASE_URL = `${env.apiBaseUrl}/api/v1`;
