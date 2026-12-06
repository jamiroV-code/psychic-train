import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { CoinGeckoAttribution } from "@/components/pair-trading/CoinGeckoAttribution";

describe("CoinGeckoAttribution", () => {
  it("reads 'Powered by CoinGecko' linked to coingecko.com in a new tab, once", () => {
    render(<CoinGeckoAttribution />);
    const links = screen.getAllByRole("link", { name: "Powered by CoinGecko" });
    expect(links).toHaveLength(1);
    expect(links[0].getAttribute("href")).toBe("https://www.coingecko.com");
    expect(links[0].getAttribute("target")).toBe("_blank");
    expect(links[0].getAttribute("rel")).toBe("noopener noreferrer");
  });
});
