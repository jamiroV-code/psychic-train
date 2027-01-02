import { Suspense } from "react";
import { BacktestDesk } from "@/components/backtest/BacktestDesk";
import { FreshnessStrip } from "@/components/screener/FreshnessStrip";
import styles from "@/components/backtest/Backtest.module.css";

export const metadata = { title: "Backtest" };

export default function BacktestPage() {
  return (
    <main className={styles.page}>
      <header className={styles.header}>
        <div className={styles.headerText}>
          <h1 className={styles.title}>Backtest</h1>
          <p className={styles.question}>
            Does this rule hold after costs, and after counting every try?
          </p>
        </div>
      </header>

      <Suspense
        fallback={
          <div className={styles.mainSurface} data-testid="backtest-page">
            <div className={styles.stateLine}>Loading ledger state…</div>
            <div className={styles.mainSurface} data-testid="backtest-main-surface" />
          </div>
        }
      >
        <BacktestDesk />
      </Suspense>

      {/* Below the main surface so incoming freshness data causes 0 px vertical shift. */}
      <FreshnessStrip domain="research_lake" />
    </main>
  );
}
