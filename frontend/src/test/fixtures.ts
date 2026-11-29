import type { SearchResult } from "../api/documents";
import { DEMO_VIN } from "../components/SearchForm";

export function result(overrides: Partial<SearchResult> = {}): SearchResult {
  return {
    vin: DEMO_VIN,
    status: "COMPLETE",
    total: 2,
    documents: [
      {
        id: "service:001",
        external_id: "001",
        vin: DEMO_VIN,
        title: "Maintenance Report",
        document_type: "MAINTENANCE",
        source: "SERVICE",
        created_at: "2026-11-20T09:00:00Z",
      },
      {
        id: "sales:001",
        external_id: "001",
        vin: DEMO_VIN,
        title: "Sales Invoice",
        document_type: "INVOICE",
        source: "SALES",
        created_at: "2026-09-15T08:00:00Z",
      },
    ],
    providers: [
      {
        source: "SALES",
        status: "SUCCESS",
        document_count: 1,
        latency_ms: 12,
        error_code: null,
      },
      {
        source: "SERVICE",
        status: "SUCCESS",
        document_count: 1,
        latency_ms: 15,
        error_code: null,
      },
    ],
    request_id: "synthetic-test-request",
    ...overrides,
  };
}

export function respond(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}
