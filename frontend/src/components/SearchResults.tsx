import type { SearchState } from "../hooks/useDocumentSearch";
import { DocumentList } from "./DocumentList";
import { Icon } from "./Icon";
import { ProviderSummary } from "./ProviderSummary";

function EmptyPanel({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="panel flex flex-col items-center px-6 py-14 text-center">
      <span className="mb-4 rounded-2xl bg-cyan-50 p-4 text-cyan-800">
        <Icon name="document" className="size-7" />
      </span>
      <h3 className="text-lg font-semibold">{title}</h3>
      <p className="mt-2 max-w-md text-sm leading-6 text-slate-500">
        {description}
      </p>
    </div>
  );
}
export function SearchResults({
  state,
  onRetry,
}: {
  state: SearchState;
  onRetry: (vin: string) => Promise<void>;
}) {
  if (state.kind === "idle")
    return (
      <EmptyPanel
        title="Your documents, together"
        description="Search a VIN to bring Sales and Service documents into one view, with every source clearly identified."
      />
    );
  if (state.kind === "loading")
    return (
      <div role="status" className="panel p-12 text-center">
        <span className="mx-auto mb-5 block size-8 animate-spin rounded-full border-2 border-cyan-100 border-t-cyan-700 motion-reduce:animate-none" />
        <h3 className="font-semibold">Searching both sources…</h3>
        <p className="mt-2 text-sm text-slate-500">
          Fetching Sales and Service documents for {state.vin}.
        </p>
      </div>
    );
  if (state.kind === "error")
    return (
      <div role="alert" className="panel border-red-200 p-8">
        <h3 className="font-semibold text-red-800">
          Search couldn’t be completed
        </h3>
        <p className="mt-2 text-sm text-slate-600">{state.message}</p>
      </div>
    );
  const { result } = state;
  const partial = result.status === "PARTIAL";
  const unavailable = result.status === "UNAVAILABLE";
  return (
    <div>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold">
            Search results{" "}
            <span className="ml-2 text-base font-normal text-slate-500">
              {result.total} {result.total === 1 ? "document" : "documents"}
            </span>
          </h2>
          <p className="mt-1 font-mono text-sm text-slate-500">{result.vin}</p>
        </div>
        <span
          className={`rounded-full px-3 py-1.5 text-sm font-medium ${result.status === "COMPLETE" ? "bg-cyan-50 text-cyan-900" : "bg-amber-50 text-amber-900"}`}
        >
          {partial
            ? "Partial results"
            : unavailable
              ? "Sources unavailable"
              : "Search complete"}
        </span>
      </div>
      {(partial || unavailable) && (
        <div
          role="alert"
          className="mb-5 rounded-xl border border-amber-200 bg-amber-50 p-5 text-amber-950"
        >
          <h3 className="font-semibold">
            {partial
              ? "Some results are missing"
              : "Both sources are unavailable"}
          </h3>
          <p className="mt-1 text-sm leading-6">
            {partial
              ? "One source could not respond. These results are incomplete, even if no documents are listed."
              : "We couldn’t retrieve documents from either source. This does not mean the vehicle has no documents."}
          </p>
          <button
            className="mt-3 text-sm font-semibold underline underline-offset-4"
            onClick={() => void onRetry(result.vin)}
          >
            Try search again
          </button>
        </div>
      )}
      <ProviderSummary providers={result.providers} />
      {result.documents.length > 0 ? (
        <section
          className="panel overflow-hidden"
          aria-label="Consolidated documents"
        >
          <div className="hidden grid-cols-[1fr_7rem_7rem_7rem] gap-4 border-b border-slate-200 bg-slate-50 px-7 py-3 text-sm font-medium text-slate-500 sm:grid">
            <span>Document</span>
            <span>Source</span>
            <span>Type</span>
            <span>Created (UTC)</span>
          </div>
          <DocumentList documents={result.documents} />
        </section>
      ) : (
        !unavailable && (
          <EmptyPanel
            title={
              partial
                ? "No documents from the available source"
                : "No documents found"
            }
            description={
              partial
                ? "The other source is unavailable. Try again later for a complete search."
                : "Both sources responded successfully. No documents were found for this VIN."
            }
          />
        )
      )}
      <p className="mt-4 break-all text-sm text-slate-500">
        Request reference: {result.request_id}
      </p>
    </div>
  );
}
