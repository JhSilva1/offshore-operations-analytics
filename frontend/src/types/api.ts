// Response shapes returned by the backend API.
// Kept in sync by hand for now; generated from OpenAPI in a later phase.

export type HealthResponse = {
  status: "ok" | "degraded";
  database: "ok" | "unavailable";
};
