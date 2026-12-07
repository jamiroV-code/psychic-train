import { formatOnchainReason } from "@/lib/format-unavailable-reason";
import type { ChainGrowth } from "@/lib/types/onchain";
import styles from "@/components/onchain/OnchainDashboard.module.css";

/** A chain with no source: a labelled card, never a chart and never a zero. */
export function UnavailableChainCard({ chain }: { chain: ChainGrowth }) {
  return (
    <section
      data-testid={`onchain-unavailable-${chain.id}`}
      data-reason={chain.unavailable_reason ?? undefined}
      className={styles.unavailableCard}
    >
      <h3>{chain.label}</h3>
      <div className={styles.unavailableReason}>
        {formatOnchainReason(chain.unavailable_reason ?? "source-unavailable")}
      </div>
    </section>
  );
}
