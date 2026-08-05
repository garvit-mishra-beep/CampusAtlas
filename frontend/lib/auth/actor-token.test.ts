import { describe, expect, it } from "vitest";
import { getActorToken, setActorToken } from "@/lib/auth/actor-token";

describe("actor-token holder", () => {
  it("stores and clears the current actor id (the API client's auth seam)", () => {
    expect(getActorToken()).toBeNull();
    setActorToken("11111111-1111-1111-1111-111111111111");
    expect(getActorToken()).toBe("11111111-1111-1111-1111-111111111111");
    setActorToken(null);
    expect(getActorToken()).toBeNull();
  });
});
