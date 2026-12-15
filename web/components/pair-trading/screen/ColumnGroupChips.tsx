"use client";

// The Screen table's column groups (UI spec 7.1, 8.7; PT-UI-2b2 D-P2b2-2): four chips and the keys 1 to 4, kept in
// `pt_cols` through `view-params.ts`. The default group (1) is not written, so the default URL stays clean.
import { useCallback } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { COLUMN_GROUP_LABEL } from "@/components/pair-trading/screen/ScreenColumns";
import { useKeyBinding } from "@/components/pair-trading/shared/SectionKeys";
import { COLUMN_GROUPS, parseViewParams, writeViewParams, type ColumnGroup } from "@/lib/pair-trading/view-params";

/** The open column group from the URL, and a setter that writes `pt_cols` and keeps every other key. */
export function useColumnGroup(): [ColumnGroup, (g: ColumnGroup) => void] {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const group = parseViewParams(params).cols;
  const set = useCallback((g: ColumnGroup) => {
    const q = new URLSearchParams(params.toString());
    const { notes: _notes, ...view } = parseViewParams(q);
    const qs = writeViewParams(q, { ...view, cols: g }).toString();
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
  }, [params, router, pathname]);
  return [group, set];
}

function GroupKey({ g, onPick }: { g: ColumnGroup; onPick: (g: ColumnGroup) => void }) {
  useKeyBinding({ keys: g, label: `Screen columns: ${COLUMN_GROUP_LABEL[g]}`, run: () => onPick(g) });
  return null;
}

export function ColumnGroupChips({ group, onPick }: { group: ColumnGroup; onPick: (g: ColumnGroup) => void }) {
  return (
    <div role="group" aria-label="Column group" className="pt-chips pt-col-groups" data-testid="pt-col-groups">
      {COLUMN_GROUPS.map((g) => (
        <button key={g} type="button" aria-pressed={group === g} data-testid={`pt-cols-${g}`} onClick={() => onPick(g)}
                aria-keyshortcuts={g}>
          <span className="pt-col-groups__key" aria-hidden="true">{g}</span> {COLUMN_GROUP_LABEL[g]}
        </button>
      ))}
      {COLUMN_GROUPS.map((g) => <GroupKey key={g} g={g} onPick={onPick} />)}
    </div>
  );
}
