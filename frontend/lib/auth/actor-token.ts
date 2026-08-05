/**
 * Actor-token holder — the seam between auth and the API client.
 *
 * The backend has no real auth yet; it identifies the caller via an `X-Actor-Id`
 * header (a documented stand-in). The AuthProvider writes the current actor id
 * here; the API client reads it. Keeping this in a tiny module (not a React
 * context) lets non-React code — the fetch client — read the actor without a
 * circular import, and means swapping to real bearer-token auth later touches
 * only this file and the client's header logic.
 */

let currentActorId: string | null = null;

export function setActorToken(actorId: string | null): void {
  currentActorId = actorId;
}

export function getActorToken(): string | null {
  return currentActorId;
}
