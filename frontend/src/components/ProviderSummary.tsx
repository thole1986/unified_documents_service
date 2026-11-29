import type { ProviderOutcome } from "../api/documents";

const labels: Record<ProviderOutcome["status"], string> = {
  SUCCESS: "Available",
  EMPTY: "Available · no documents",
  TIMEOUT: "Timed out",
  FAILED: "Unavailable",
  CIRCUIT_OPEN: "Temporarily paused",
  OVERLOADED: "Busy",
};

export function SourceLabel({ source }: { source: string }) {
  return (
    <span
      className={`inline-flex rounded-md px-2.5 py-1 text-sm font-medium ${source === "SALES" ? "bg-cyan-50 text-cyan-900" : "bg-indigo-50 text-indigo-800"}`}
    >
      {source === "SALES" ? "Sales" : source === "SERVICE" ? "Service" : source}
    </span>
  );
}

export function ProviderSummary({
  providers,
}: {
  providers: ProviderOutcome[];
}) {
  return (
    <ul
      aria-label="Source availability"
      className="mb-6 grid gap-3 sm:grid-cols-2"
    >
      {providers.map((provider) => {
        const healthy =
          provider.status === "SUCCESS" || provider.status === "EMPTY";
        return (
          <li
            key={provider.source}
            className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3"
          >
            <SourceLabel source={provider.source} />
            <span
              className={`text-sm ${healthy ? "text-slate-600" : "font-medium text-amber-900"}`}
            >
              {labels[provider.status]}
              {healthy && ` · ${provider.document_count} found`}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
