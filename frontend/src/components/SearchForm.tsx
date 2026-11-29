import { useState } from "react";
import { Icon } from "./Icon";

export const DEMO_VIN = "1HGCM82633A004352";

export function SearchForm({
  onSearch,
  validation,
  loading,
}: {
  onSearch: (vin: string) => Promise<void>;
  validation: string;
  loading: boolean;
}) {
  const [vin, setVin] = useState("");
  return (
    <section className="panel p-6 sm:p-8" aria-labelledby="search-heading">
      <div className="mb-6 flex items-start gap-3">
        <span className="rounded-xl bg-cyan-50 p-3 text-cyan-800">
          <Icon name="search" />
        </span>
        <div>
          <h2 id="search-heading" className="text-lg font-semibold">
            Find vehicle documents
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            One VIN. Documents from both departments.
          </p>
        </div>
      </div>
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          void onSearch(vin);
        }}
      >
        <label htmlFor="vin" className="mb-2 block text-sm font-semibold">
          Vehicle identification number (VIN)
        </label>
        <div className="flex flex-col gap-3 sm:flex-row">
          <input
            id="vin"
            name="vin"
            value={vin}
            onChange={(event) => setVin(event.target.value)}
            placeholder="Enter 17-character VIN"
            autoComplete="off"
            autoCapitalize="characters"
            spellCheck={false}
            aria-invalid={Boolean(validation)}
            aria-describedby={validation ? "vin-error vin-hint" : "vin-hint"}
            className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-4 py-3 font-mono text-base tracking-wider placeholder:font-sans placeholder:tracking-normal"
          />
          <button type="submit" className="primary-button">
            <Icon name="search" />
            {loading ? "Search again" : "Search documents"}
          </button>
        </div>
        <p id="vin-hint" className="mt-2 text-sm text-slate-500">
          17 letters and numbers. The letters I, O and Q are not used.
        </p>
        {validation && (
          <p
            id="vin-error"
            role="alert"
            className="mt-2 text-sm font-medium text-red-700"
          >
            {validation}
          </p>
        )}
      </form>
      <div className="mt-6 flex flex-wrap items-center gap-x-3 gap-y-2 border-t border-slate-100 pt-5 text-sm">
        <span className="text-slate-500">Just exploring?</span>
        <button
          className="font-medium text-cyan-800 underline decoration-cyan-300 underline-offset-4"
          onClick={() => {
            setVin(DEMO_VIN);
            void onSearch(DEMO_VIN);
          }}
        >
          Try demo VIN
        </button>
        <span className="font-mono text-slate-500">{DEMO_VIN}</span>
      </div>
    </section>
  );
}
