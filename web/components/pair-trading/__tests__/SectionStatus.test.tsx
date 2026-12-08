import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { SectionStatus } from "@/components/pair-trading/status/SectionStatus";
import { forbiddenIn, sectionResponse } from "@/components/pair-trading/__tests__/fixtures";
import type { CollectionResponse } from "@/lib/types/pair-trading/collection";

const NO_COLLECTION = () => new Promise<CollectionResponse>(() => {});

// B-l (CR-P06-REASON): one closed reason code per source, shown as a fixed phrase; never free text or counts.
describe("SectionStatus reason column", () => {
  it("shows the phrase of each closed code and nothing for a source without a reason", async () => {
    const data = sectionResponse();
    data.sources = [
      { ...data.sources[0], reason: null },
      { ...data.sources[1], reason: "archive_flagged" },
      { ...data.sources[2], reason: "some_new_code" },
    ];
    const { container } = render(<SectionStatus fetchData={() => Promise.resolve(data)} fetchCollection={NO_COLLECTION} />);
    const flagged = await screen.findByTestId(`pt-status-reason-${data.sources[1].source_id}`);
    expect(flagged.textContent).toBe("review needed");
    expect(flagged.getAttribute("data-reason")).toBe("archive_flagged");
    expect(screen.getByTestId(`pt-status-reason-${data.sources[0].source_id}`).textContent).toBe("");
    expect(screen.getByTestId(`pt-status-reason-${data.sources[2].source_id}`).textContent).toBe("unclassified error");
    expect(container.textContent).not.toMatch(/\d+ cited pages/);
    expect(forbiddenIn(container)).toEqual([]);
  });

  it("keeps working for a status row without the reason field", async () => {
    render(<SectionStatus fetchData={() => Promise.resolve(sectionResponse())} fetchCollection={NO_COLLECTION} />);
    const id = sectionResponse().sources[0].source_id;
    expect((await screen.findByTestId(`pt-status-reason-${id}`)).textContent).toBe("");
  });
});
