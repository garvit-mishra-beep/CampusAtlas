/** A random client id (UUID where available, timestamp fallback). Used to make
 *  client-assembled answers and study entries addressable. */
export function randomId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}
