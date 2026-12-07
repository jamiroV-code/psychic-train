import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChartMarkersProvider, useChartMarkers } from "@/components/chart/ChartMarkersProvider";
import { TimeMarkerArmedBar } from "@/components/chart/TimeMarkerArmedBar";
import { TimeMarkersControl } from "@/components/chart/TimeMarkersControl";

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function Harness({ onPlaced }: { onPlaced?: (ts: string) => void }) {
  const markers = useChartMarkers();
  const armed = markers.guideStore.getState().armed;
  return (
    <div>
      <button
        type="button"
        data-testid="time-marker-place-toggle"
        aria-pressed={armed}
        onClick={(e) => {
          markers.clearMutationError();
          e.currentTarget.blur();
          markers.guideStore.setArmed(!markers.guideStore.getState().armed);
        }}
      >
        Place line
      </button>
      <button
        type="button"
        data-testid="time-markers-open"
        onClick={() => markers.openDialog()}
      >
        Time markers ({markers.collection?.markers.length ?? "…"})
      </button>
      <button
        type="button"
        data-testid="set-cursor"
        onClick={() => markers.guideStore.setCursor(Date.parse("2026-11-27T12:34:56.789Z"))}
      >
        Set cursor
      </button>
      <input type="text" aria-label="Sample input" />
      {markers.loadError && (
        <span data-testid="markers-load-error" role="alert">
          {markers.loadError.message}
          <button type="button" data-testid="markers-retry" onClick={() => void markers.retry()}>
            Retry markers
          </button>
        </span>
      )}
      {!markers.open && markers.mutationError && (
        <p data-testid="markers-mutation-error" role="alert">
          {markers.mutationError.message}
        </p>
      )}
      <TimeMarkerArmedBar onPlaced={onPlaced} />
      <TimeMarkersControl />
    </div>
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("TimeMarkersControl & TimeMarkerArmedBar", () => {
  it("renders dialog-only TimeMarkersControl, opens via global trigger, and restores focus on close", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => json({ version: 1, revision: 1, saved_at: null, markers: [] })),
    );
    render(
      <ChartMarkersProvider>
        <Harness />
      </ChartMarkersProvider>,
    );
    await waitFor(() => expect(screen.getByTestId("time-markers-open")).toHaveTextContent("Time markers (0)"));
    // No duplicate top-left section trigger strip.
    expect(screen.queryByRole("region", { name: "Global time markers" })).toBeNull();

    const trigger = screen.getByTestId("time-markers-open");
    fireEvent.click(trigger);
    const dialog = screen.getByRole("dialog", { name: "Time markers" }) as HTMLDialogElement;
    expect(dialog.open).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: "Close time markers" }));
    await waitFor(() => expect(dialog.open).toBe(false));
    expect(document.activeElement).toBe(trigger);
  });

  it("transfers focus to armed bar, saves immediately on Enter via UTC wall_time, and disarms", async () => {
    const postBodies: unknown[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (_url: string, init?: RequestInit) => {
        if (init?.method === "POST") {
          postBodies.push(JSON.parse(String(init.body)));
          return json({
            version: 1,
            revision: 2,
            saved_at: "2026-11-27T12:35:00Z",
            markers: [{ id: "m1", timestamp: "2026-11-27T12:34:56.789Z", label: null }],
          });
        }
        return json({ version: 1, revision: 1, saved_at: null, markers: [] });
      }),
    );
    const onPlaced = vi.fn();
    render(
      <ChartMarkersProvider>
        <Harness onPlaced={onPlaced} />
      </ChartMarkersProvider>,
    );
    await waitFor(() => expect(screen.getByTestId("time-markers-open")).toHaveTextContent("Time markers (0)"));

    // Unarmed Enter does nothing.
    fireEvent.keyDown(document.body, { key: "Enter" });
    expect(postBodies).toHaveLength(0);

    fireEvent.click(screen.getByTestId("time-marker-place-toggle"));
    const bar = await screen.findByTestId("time-marker-armed-bar");
    expect(document.activeElement).toBe(bar);
    expect(screen.getByTestId("time-marker-commit")).toBeDisabled();

    fireEvent.click(screen.getByTestId("set-cursor"));
    expect(screen.getByTestId("time-marker-guide-readout").textContent).toContain("2026-11-27");
    expect(screen.getByTestId("time-marker-commit")).toBeEnabled();

    // Enter inside a text input is ignored even while armed.
    const input = screen.getByLabelText("Sample input");
    input.focus();
    fireEvent.keyDown(input, { key: "Enter" });
    expect(postBodies).toHaveLength(0);

    // Focusing armed bar and pressing Enter commits immediately without opening dialog.
    bar.focus();
    await act(async () => {
      fireEvent.keyDown(bar, { key: "Enter" });
    });
    await waitFor(() => expect(postBodies).toHaveLength(1));
    expect(postBodies[0]).toEqual({
      revision: 1,
      zone: "UTC",
      wall_time: "2026-11-27T12:34:56.789",
    });
    expect(onPlaced).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId("time-marker-armed-bar")).toBeNull();
  });

  it("cancels on Escape without saving and surfaces mutationError on failed create", async () => {
    let failPost = true;
    vi.stubGlobal(
      "fetch",
      vi.fn(async (_url: string, init?: RequestInit) => {
        if (init?.method === "POST" && failPost) {
          return json({ detail: "storage busy" }, 500);
        }
        return json({ version: 1, revision: 1, saved_at: null, markers: [] });
      }),
    );
    render(
      <ChartMarkersProvider>
        <Harness />
      </ChartMarkersProvider>,
    );
    await waitFor(() => expect(screen.getByTestId("time-markers-open")).toHaveTextContent("Time markers (0)"));

    // Arm and cancel via Escape.
    fireEvent.click(screen.getByTestId("time-marker-place-toggle"));
    const bar = await screen.findByTestId("time-marker-armed-bar");
    fireEvent.keyDown(bar, { key: "Escape" });
    expect(screen.queryByTestId("time-marker-armed-bar")).toBeNull();

    // Arm, aim, fail POST -> mutationError surfaces and bar stays armed.
    fireEvent.click(screen.getByTestId("time-marker-place-toggle"));
    await screen.findByTestId("time-marker-armed-bar");
    fireEvent.click(screen.getByTestId("set-cursor"));
    await act(async () => {
      fireEvent.click(screen.getByTestId("time-marker-commit"));
    });
    await waitFor(() => expect(screen.getByTestId("markers-mutation-error")).toBeInTheDocument());
    expect(screen.getByTestId("time-marker-armed-bar")).toBeInTheDocument();
    failPost = false;
  });

  it("surfaces loadError and recovers on Retry markers", async () => {
    let calls = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        calls += 1;
        if (calls === 1) return json({ detail: "markers unavailable" }, 503);
        return json({ version: 1, revision: 1, saved_at: null, markers: [] });
      }),
    );
    render(
      <ChartMarkersProvider>
        <Harness />
      </ChartMarkersProvider>,
    );
    await waitFor(() => expect(screen.getByTestId("markers-load-error")).toBeInTheDocument());
    fireEvent.click(screen.getByTestId("markers-retry"));
    await waitFor(() => expect(screen.queryByTestId("markers-load-error")).toBeNull());
  });
});
