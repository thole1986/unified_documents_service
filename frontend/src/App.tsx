import { Icon } from "./components/Icon";
import { SearchForm } from "./components/SearchForm";
import { SearchResults } from "./components/SearchResults";
import { useDocumentSearch } from "./hooks/useDocumentSearch";

export default function App() {
  const { state, validation, search } = useDocumentSearch();
  return (
    <div className="min-h-screen">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:z-10 focus:bg-white focus:p-4"
      >
        Skip to document search
      </a>
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-5">
          <a
            href="/"
            aria-label="Keyloop document workspace home"
            className="flex items-center gap-3"
          >
            <span className="rounded-xl bg-cyan-700 p-2.5 text-white">
              <Icon name="layers" />
            </span>
            <span className="text-xl font-bold tracking-tight">
              keyloop<span className="text-cyan-700">.</span>
            </span>
            <span className="ml-3 hidden border-l border-slate-200 pl-5 text-sm text-slate-500 sm:block">
              Document workspace
            </span>
          </a>
        </div>
      </header>
      <main
        id="main"
        className="mx-auto max-w-5xl px-5 pb-16 pt-10 sm:px-8 sm:pt-14"
      >
        <div className="mb-8">
          <h1 className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl">
            Vehicle document viewer
          </h1>
          <p className="mt-4 max-w-xl text-base leading-7 text-slate-600">
            Find the vehicle paperwork you need, across Sales and Service,
            without switching systems.
          </p>
        </div>
        <SearchForm
          onSearch={search}
          validation={validation}
          loading={state.kind === "loading"}
        />
        <div className="my-6 flex flex-wrap items-center gap-x-6 gap-y-2 px-1 text-sm text-slate-500">
          <span className="flex items-center gap-2">
            <Icon name="layers" className="size-4" />
            Two independent sources
          </span>
          <span className="flex items-center gap-2">
            <Icon name="shield" className="size-4" />
            Metadata only
          </span>
          <span>Newest documents first</span>
        </div>
        <section
          aria-label="Search outcome"
          aria-live="polite"
          aria-atomic="false"
        >
          <SearchResults state={state} onRetry={search} />
        </section>
        <footer className="mt-10 border-t border-slate-200 pt-6 text-sm leading-6 text-slate-500">
          Synthetic data only · Local demo without authentication.
          <br />
          Document previews and downloads are outside this demo’s scope.
        </footer>
      </main>
    </div>
  );
}
