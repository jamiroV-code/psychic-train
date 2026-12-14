"use client";

// Drawer (UI spec 6.9; P1-8) on the Skeleton v5 Dialog (Zag), so it needs no new dependency. From 1024 px it opens on
// the right at 420 px; under 768 px it is a bottom sheet up to 85 dvh (pair-trading.css). The focus trap runs only
// while the drawer is modal; Escape closes it and focus returns to the control that opened it.
import type { ReactNode } from "react";
import { Dialog, Portal } from "@skeletonlabs/skeleton-react";

export interface DrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: ReactNode;
  children: ReactNode;
  /** Modal: traps focus, blocks the page behind and closes on an outside click. Non-modal: none of those. */
  modal?: boolean;
  /** Where focus goes on close when the opener is gone. */
  finalFocus?: () => HTMLElement | null;
  /** Where focus goes on open (default: the first focusable element). */
  initialFocus?: () => HTMLElement | null;
  /** "default": the side drawer; "wide": up to 1,200 px for a table; "center": a centred dialog (key list, palette). */
  size?: "default" | "wide" | "center";
  testId?: string;
}

export function Drawer({ open, onOpenChange, title, children, modal = true, finalFocus, initialFocus, size = "default",
                         testId = "pt-drawer" }: DrawerProps) {
  return (
    <Dialog open={open} onOpenChange={(d) => onOpenChange(d.open)} modal={modal} trapFocus={modal}
            preventScroll={modal} closeOnInteractOutside={modal} closeOnEscape restoreFocus
            finalFocusEl={finalFocus} initialFocusEl={initialFocus}>
      {open && (
        <Portal>
          {modal && <Dialog.Backdrop className="pt-sheet__backdrop" />}
          <Dialog.Positioner className="pt-sheet__positioner" data-modal={modal ? "true" : "false"}>
            <Dialog.Content className={`pt-sheet pt-sheet--${size}`} data-testid={testId}>
              <header className="pt-sheet__head">
                <Dialog.Title className="pt-sheet__title">{title}</Dialog.Title>
                <Dialog.CloseTrigger className="pt-sheet__close" data-testid={`${testId}-close`}>Close</Dialog.CloseTrigger>
              </header>
              <div className="pt-sheet__body">{children}</div>
            </Dialog.Content>
          </Dialog.Positioner>
        </Portal>
      )}
    </Dialog>
  );
}
