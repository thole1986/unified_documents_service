import { z } from "zod";

const documentSchema = z.object({
  id: z.string(),
  external_id: z.string(),
  vin: z.string(),
  title: z.string(),
  document_type: z.enum(["INVOICE", "CONTRACT", "MAINTENANCE", "OTHER"]),
  source: z.string(),
  created_at: z.iso.datetime({ offset: true }),
});
const providerSchema = z.object({
  source: z.string(),
  status: z.enum([
    "SUCCESS",
    "EMPTY",
    "TIMEOUT",
    "FAILED",
    "CIRCUIT_OPEN",
    "OVERLOADED",
  ]),
  document_count: z.number().int().nonnegative().nullable(),
  latency_ms: z.number().nonnegative(),
  error_code: z.string().nullable(),
});
const searchSchema = z.object({
  vin: z.string(),
  status: z.enum(["COMPLETE", "PARTIAL", "UNAVAILABLE"]),
  total: z.number().int().nonnegative(),
  documents: z.array(documentSchema),
  providers: z.array(providerSchema).min(1),
  request_id: z.string(),
});
export type VehicleDocument = z.infer<typeof documentSchema>;
export type ProviderOutcome = z.infer<typeof providerSchema>;
export type SearchResult = z.infer<typeof searchSchema>;

export class SearchError extends Error {
  constructor(public readonly kind: "validation" | "unexpected") {
    super(kind);
  }
}

export function normalizeVin(input: string): string | null {
  const trimmed = input.trim();
  if (!/^[\x00-\x7F]*$/.test(trimmed)) return null;
  const vin = trimmed.toUpperCase();
  return /^[A-HJ-NPR-Z0-9]{17}$/.test(vin) ? vin : null;
}

export async function searchDocuments(
  vin: string,
  signal: AbortSignal,
): Promise<SearchResult> {
  const response = await fetch(
    `/api/v1/vehicles/${encodeURIComponent(vin)}/documents`,
    {
      signal,
      cache: "no-store",
      redirect: "error",
    },
  );
  if (response.status === 422) throw new SearchError("validation");
  if (response.status !== 200 && response.status !== 503)
    throw new SearchError("unexpected");
  const parsed = searchSchema.safeParse(await response.json());
  if (!parsed.success) throw new SearchError("unexpected");
  const result = parsed.data;
  const successes = result.providers.filter(
    (p) => p.status === "SUCCESS" || p.status === "EMPTY",
  ).length;
  const expected =
    successes === result.providers.length
      ? "COMPLETE"
      : successes
        ? "PARTIAL"
        : "UNAVAILABLE";
  if (
    result.vin !== vin ||
    result.total !== result.documents.length ||
    result.documents.some((doc) => doc.vin !== vin) ||
    result.status !== expected ||
    (response.status === 503) !== (result.status === "UNAVAILABLE")
  ) {
    throw new SearchError("unexpected");
  }
  return result;
}
