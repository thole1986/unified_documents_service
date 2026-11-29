import { describe, expect, it, vi } from "vitest";
import { normalizeVin, searchDocuments } from "./documents";
import { DEMO_VIN } from "../components/SearchForm";
import { respond, result } from "../test/fixtures";

describe("VIN boundary", () => {
  it("normalizes ASCII input and rejects excluded letters, lengths and Unicode case folding", () => {
    expect(normalizeVin(`  ${DEMO_VIN.toLowerCase()}  `)).toBe(DEMO_VIN);
    for (const input of [
      "",
      "123",
      "IHGCM82633A004352",
      "OHGCM82633A004352",
      "QHGCM82633A004352",
      "ſHGCM82633A004352",
    ])
      expect(normalizeVin(input)).toBeNull();
  });
});

describe("API contract", () => {
  it("uses encoded same-origin fetch, cancellation and no storage", async () => {
    const fetch = vi.fn().mockResolvedValue(respond(result()));
    vi.stubGlobal("fetch", fetch);
    const signal = new AbortController().signal;
    expect(await searchDocuments(DEMO_VIN, signal)).toEqual(result());
    expect(fetch).toHaveBeenCalledWith(
      `/api/v1/vehicles/${DEMO_VIN}/documents`,
      { signal, cache: "no-store", redirect: "error" },
    );
  });
  it.each([
    ["invalid body", {}, 200],
    ["wrong VIN", result({ vin: "JH4KA8260MC000000" }), 200],
    ["wrong count", result({ total: 9 }), 200],
    ["wrong HTTP outcome", result(), 503],
    ["incorrect completeness", result({ status: "PARTIAL" }), 200],
    ["unexpected server failure", { detail: "sensitive internal error" }, 500],
  ])("rejects %s", async (_label, body, status) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(respond(body, status)));
    await expect(
      searchDocuments(DEMO_VIN, new AbortController().signal),
    ).rejects.toThrow("unexpected");
  });
});
