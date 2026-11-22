/** CoinGecko attribution (REF 16.4, CoinGecko terms 4.3): one neutral line on every section page. */
export function CoinGeckoAttribution() {
  return (
    <p data-testid="pt-coingecko-attribution" style={{ fontSize: 12, margin: "4px 0" }}>
      <a href="https://www.coingecko.com" target="_blank" rel="noopener noreferrer" style={{ color: "inherit" }}>
        Powered by CoinGecko
      </a>
    </p>
  );
}
