import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import App from "./App";
import { respond, result } from "./test/fixtures";

async function demo() {
  const user = userEvent.setup();
  await user.click(screen.getByRole("button", { name: "Try demo VIN" }));
  return user;
}
const emptyProviders = result().providers.map((p) => ({
  ...p,
  status: "EMPTY" as const,
  document_count: 0,
}));
const failed = {
  source: "SERVICE",
  status: "TIMEOUT" as const,
  document_count: null,
  latency_ms: 2500,
  error_code: "PROVIDER_TIMEOUT",
};

describe("document workspace", () => {
  it("starts with an accessible form and rejects invalid VIN without calling upstream", async () => {
    const fetch = vi.fn();
    vi.stubGlobal("fetch", fetch);
    render(<App />);
    const user = userEvent.setup();
    await user.tab();
    expect(screen.getByText("Skip to document search")).toHaveFocus();
    await user.click(
      screen.getByLabelText("Vehicle identification number (VIN)"),
    );
    await user.keyboard("invalid{Enter}");
    expect(screen.getByRole("alert")).toHaveTextContent("17-character VIN");
    expect(screen.getByRole("textbox")).toHaveAttribute("aria-invalid", "true");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("shows loading then preserves API ordering and source-qualified identity", async () => {
    let resolve!: (response: Response) => void;
    vi.stubGlobal(
      "fetch",
      vi.fn(
        () =>
          new Promise<Response>((done) => {
            resolve = done;
          }),
      ),
    );
    render(<App />);
    await demo();
    expect(screen.getByRole("status")).toHaveTextContent(
      "Searching both sources",
    );
    await act(async () => resolve(respond(result())));
    const rows = within(
      screen.getByRole("list", { name: "Vehicle documents" }),
    ).getAllByRole("listitem");
    expect(rows).toHaveLength(2);
    expect(rows[0]).toHaveTextContent("Maintenance Report");
    expect(rows[0]).toHaveTextContent("Service");
    expect(rows[1]).toHaveTextContent("Sales Invoice");
    expect(rows[1]).toHaveTextContent("Sales");
    expect(screen.getByText("Search complete")).toBeInTheDocument();
  });

  it("distinguishes successful empty results", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          respond(
            result({ total: 0, documents: [], providers: emptyProviders }),
          ),
        ),
    );
    render(<App />);
    await demo();
    expect(await screen.findByText("No documents found")).toBeInTheDocument();
    expect(
      screen.getByText(
        "Both sources responded successfully. No documents were found for this VIN.",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it.each([true, false])(
    "warns for partial results, empty=%s",
    async (empty) => {
      const body = result({
        status: "PARTIAL",
        total: empty ? 0 : 1,
        documents: empty ? [] : [result().documents[1]],
        providers: [
          {
            ...emptyProviders[0],
            status: empty ? "EMPTY" : "SUCCESS",
            document_count: empty ? 0 : 1,
          },
          failed,
        ],
      });
      vi.stubGlobal("fetch", vi.fn().mockResolvedValue(respond(body)));
      render(<App />);
      await demo();
      expect(await screen.findByRole("alert")).toHaveTextContent(
        "These results are incomplete",
      );
      expect(screen.getByText("Partial results")).toBeInTheDocument();
      expect(screen.queryByText("Search complete")).not.toBeInTheDocument();
      if (empty)
        expect(
          screen.getByText("No documents from the available source"),
        ).toBeInTheDocument();
      else expect(screen.getByText("Sales Invoice")).toBeInTheDocument();
    },
  );

  it("handles the 503 envelope and lets the user retry to recovery", async () => {
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(
        respond(
          result({
            status: "UNAVAILABLE",
            total: 0,
            documents: [],
            providers: [{ ...failed, source: "SALES" }, failed],
          }),
          503,
        ),
      )
      .mockResolvedValueOnce(respond(result()));
    vi.stubGlobal("fetch", fetch);
    render(<App />);
    const user = await demo();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Both sources are unavailable",
    );
    expect(screen.queryByText("No documents found")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Try search again" }));
    expect(await screen.findByText("Search complete")).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledTimes(2);
  });

  it.each(["network", "server", "malformed", "validation"])(
    "handles %s errors safely",
    async (mode) => {
      const fetch =
        mode === "network"
          ? vi
              .fn()
              .mockRejectedValue(new TypeError("private connection details"))
          : vi
              .fn()
              .mockResolvedValue(
                mode === "malformed"
                  ? new Response("<html>")
                  : respond(
                      { detail: "private server details" },
                      mode === "validation" ? 422 : 500,
                    ),
              );
      vi.stubGlobal("fetch", fetch);
      render(<App />);
      await demo();
      expect(await screen.findByRole("alert")).toHaveTextContent(
        mode === "validation"
          ? "This VIN was rejected"
          : "Search couldn’t be completed",
      );
      expect(screen.queryByText(/private/)).not.toBeInTheDocument();
    },
  );

  it("aborts an old search and ignores its late completion even if transport ignores abort", async () => {
    const pending: {
      resolve: (response: Response) => void;
      signal: AbortSignal;
    }[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(
        (_url: string, options: RequestInit) =>
          new Promise<Response>((resolve) =>
            pending.push({ resolve, signal: options.signal as AbortSignal }),
          ),
      ),
    );
    render(<App />);
    const user = await demo();
    const nextVin = "JH4KA8260MC000000";
    await user.clear(screen.getByRole("textbox"));
    await user.type(screen.getByRole("textbox"), `${nextVin}{Enter}`);
    expect(pending[0].signal.aborted).toBe(true);
    await act(async () =>
      pending[1].resolve(
        respond(
          result({
            vin: nextVin,
            documents: [],
            total: 0,
            providers: emptyProviders,
          }),
        ),
      ),
    );
    expect(screen.getByText("No documents found")).toBeInTheDocument();
    await act(async () => pending[0].resolve(respond(result())));
    expect(screen.queryByText("Sales Invoice")).not.toBeInTheDocument();
    expect(screen.getByText(nextVin)).toBeInTheDocument();
  });

  it("invalid newer input supersedes an in-flight search", async () => {
    let resolve!: (response: Response) => void;
    vi.stubGlobal(
      "fetch",
      vi.fn(
        () =>
          new Promise<Response>((done) => {
            resolve = done;
          }),
      ),
    );
    render(<App />);
    const user = await demo();
    await user.clear(screen.getByRole("textbox"));
    await user.keyboard("bad{Enter}");
    await act(async () => resolve(respond(result())));
    expect(screen.getByRole("alert")).toHaveTextContent("17-character VIN");
    expect(screen.queryByText("Sales Invoice")).not.toBeInTheDocument();
  });

  it("cancels the request on unmount", async () => {
    let signal: AbortSignal | undefined;
    vi.stubGlobal(
      "fetch",
      vi.fn((_url: string, options: RequestInit) => {
        signal = options.signal as AbortSignal;
        return new Promise(() => {});
      }),
    );
    const view = render(<App />);
    await demo();
    view.unmount();
    expect(signal?.aborted).toBe(true);
  });
});
