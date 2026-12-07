import { OnchainDashboard } from "@/components/onchain/OnchainDashboard";
import { FreshnessStrip } from "@/components/screener/FreshnessStrip";
import styles from "@/components/onchain/OnchainDashboard.module.css";

export const metadata = { title: "On-chain growth" };

export default function OnchainPage() {
  return (
    <main>
      <div className={styles.workbench} style={{ paddingBottom: 0 }}>
        <header className={styles.pageHead}>
          <div>
            <h1>On-chain participant growth</h1>
            <p className={styles.pageSubtitle}>
              Daily active addresses and transactions across tracked networks, smoothed on closed UTC days.
            </p>
          </div>
        </header>
        <FreshnessStrip domain="onchain" />
      </div>
      <OnchainDashboard />
    </main>
  );
}
