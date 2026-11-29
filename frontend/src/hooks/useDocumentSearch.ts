import { useEffect, useRef, useState } from "react";
import { normalizeVin, SearchError, searchDocuments } from "../api/documents";
import type { SearchResult } from "../api/documents";

export type SearchState =
  | { kind: "idle" }
  | { kind: "loading"; vin: string }
  | { kind: "result"; result: SearchResult }
  | { kind: "error"; message: string };

export function useDocumentSearch() {
  const [state, setState] = useState<SearchState>({ kind: "idle" });
  const [validation, setValidation] = useState("");
  const active = useRef<AbortController | null>(null);
  const sequence = useRef(0);

  useEffect(
    () => () => {
      sequence.current++;
      active.current?.abort();
    },
    [],
  );

  async function search(input: string) {
    const id = ++sequence.current;
    active.current?.abort();
    const vin = normalizeVin(input);
    if (!vin) {
      setValidation(
        "Enter a 17-character VIN using letters and numbers, excluding I, O and Q.",
      );
      setState({ kind: "idle" });
      return;
    }
    setValidation("");
    const controller = new AbortController();
    active.current = controller;
    setState({ kind: "loading", vin });
    try {
      const result = await searchDocuments(vin, controller.signal);
      if (sequence.current === id) setState({ kind: "result", result });
    } catch (error) {
      if (sequence.current !== id || controller.signal.aborted) return;
      if (error instanceof SearchError && error.kind === "validation") {
        setValidation("This VIN was rejected. Check the VIN and try again.");
        setState({ kind: "idle" });
      } else {
        setState({
          kind: "error",
          message:
            "We couldn’t complete your search. Check your connection and try again.",
        });
      }
    }
  }
  return { state, validation, search };
}
