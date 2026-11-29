import type { VehicleDocument } from "../api/documents";
import { Icon } from "./Icon";
import { SourceLabel } from "./ProviderSummary";

const types = {
  INVOICE: "Invoice",
  CONTRACT: "Contract",
  MAINTENANCE: "Maintenance",
  OTHER: "Other",
};
const dateFormat = new Intl.DateTimeFormat("en-GB", {
  day: "2-digit",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

export function DocumentList({ documents }: { documents: VehicleDocument[] }) {
  return (
    <ul aria-label="Vehicle documents" className="divide-y divide-slate-100">
      {documents.map((doc) => (
        <li
          key={doc.id}
          className="grid gap-4 px-5 py-5 sm:grid-cols-[1fr_7rem_7rem_7rem] sm:items-center sm:px-7"
        >
          <div className="flex min-w-0 items-center gap-4">
            <span className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-slate-500">
              <Icon name="document" />
            </span>
            <div className="min-w-0">
              <h3 className="break-words font-semibold">{doc.title}</h3>
              <p className="mt-1 break-all font-mono text-sm text-slate-500">
                ID {doc.id}
              </p>
            </div>
          </div>
          <div>
            <SourceLabel source={doc.source} />
          </div>
          <span className="text-sm text-slate-600">
            {types[doc.document_type]}
          </span>
          <time dateTime={doc.created_at} className="text-sm text-slate-600">
            {dateFormat.format(new Date(doc.created_at))}
          </time>
        </li>
      ))}
    </ul>
  );
}
