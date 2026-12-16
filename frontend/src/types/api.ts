// Response shapes returned by the backend API.
// Kept in sync by hand for now; generated from OpenAPI in a later phase.

export type HealthResponse = {
  status: "ok" | "degraded";
  database: "ok" | "unavailable";
};

/** GET /auth/me */
export type User = {
  id: number;
  email: string;
  full_name: string;
  role: string;
  permissions: string[];
};

/** POST /auth/login */
export type LoginResponse = {
  user: User;
  expires_at: string;
};
