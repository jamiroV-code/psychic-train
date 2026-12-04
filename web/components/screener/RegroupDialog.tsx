"use client";

import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { AddCoinForm } from "@/components/screener/AddCoinForm";
import { CoinActions } from "@/components/screener/CoinActions";
import type { GroupOption } from "@/components/screener/CoinGroup";
import { useVariant } from "@/components/screener/VariantProvider";
import { countText } from "@/lib/screener-variant";
import type { LayoutGroup } from "@/lib/types/layout";

export interface RegroupDialogProps {
  groups: readonly LayoutGroup[];
  groupOptions: readonly GroupOption[];
  coinCount: number;
  editable: boolean;
  status: "loading" | "ready" | "failed";
  notice: string;
  saveError: string;
  actionError: string;
  onRetryLayout: () => void;
  addCoin: (symbol: string, groupId?: string) => Promise<unknown>;
  onAdded: (symbol: string) => void;
  onCreateGroup: (name: string) => { ok: true; id: string } | { ok: false; error: string };
  onRenameGroup: (groupId: string, name: string) => string | null;
  onMoveGroup: (groupId: string, delta: -1 | 1) => void;
  onDeleteGroup: (groupId: string) => void;
  onMoveCoin: (symbol: string, delta: -1 | 1) => void;
  onMoveCoinToGroup: (symbol: string, groupId: string) => void;
  onRemoveCoin: (symbol: string) => void;
  onClose: () => void;
}

/**
 * Centered native <dialog> organizer for groups and assets.
 * Leaves the underlying board, cards, and charts undisturbed.
 */
export function RegroupDialog({
  groups,
  groupOptions,
  coinCount,
  editable,
  status,
  notice,
  saveError,
  actionError,
  onRetryLayout,
  addCoin,
  onAdded,
  onCreateGroup,
  onRenameGroup,
  onMoveGroup,
  onDeleteGroup,
  onMoveCoin,
  onMoveCoinToGroup,
  onRemoveCoin,
  onClose,
}: RegroupDialogProps) {
  const variant = useVariant();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const backdropDownRef = useRef(false);
  const newGroupId = useId();
  const renameBaseId = useId();

  const [creating, setCreating] = useState(false);
  const [newName, setNewName] = useState("");
  const [newError, setNewError] = useState("");
  const newGroupBtnRef = useRef<HTMLButtonElement>(null);

  const [renamingGroupId, setRenamingGroupId] = useState<string | null>(null);
  const [renameDraft, setRenameDraft] = useState("");
  const [renameError, setRenameError] = useState("");
  const renameInputRef = useRef<HTMLInputElement>(null);

  const [confirmingDeleteId, setConfirmingDeleteId] = useState<string | null>(null);

  useEffect(() => {
    const node = dialogRef.current;
    if (!node) return;
    if (!node.open) node.showModal();
    return () => {
      if (node.open) node.close();
    };
  }, []);

  useEffect(() => {
    if (renamingGroupId) renameInputRef.current?.focus();
  }, [renamingGroupId]);

  const cancelCreate = () => {
    setCreating(false);
    setNewName("");
    setNewError("");
    requestAnimationFrame(() => newGroupBtnRef.current?.focus({ preventScroll: true }));
  };

  const cancelRename = (groupId: string) => {
    setRenamingGroupId(null);
    setRenameDraft("");
    setRenameError("");
    requestAnimationFrame(() => {
      const escaped = typeof CSS !== "undefined" && typeof CSS.escape === "function"
        ? CSS.escape(`rename-group-${groupId}`)
        : `rename-group-${groupId}`.replace(/["\\]/g, "\\$&");
      dialogRef.current?.querySelector<HTMLElement>(`[data-testid="${escaped}"]`)?.focus({ preventScroll: true });
    });
  };

  const cancelDelete = (groupId: string) => {
    setConfirmingDeleteId(null);
    requestAnimationFrame(() => {
      const escaped = typeof CSS !== "undefined" && typeof CSS.escape === "function"
        ? CSS.escape(`delete-group-${groupId}`)
        : `delete-group-${groupId}`.replace(/["\\]/g, "\\$&");
      dialogRef.current?.querySelector<HTMLElement>(`[data-testid="${escaped}"]`)?.focus({ preventScroll: true });
    });
  };

  const onNewGroupKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      cancelCreate();
    } else if (e.key === "Enter") {
      e.preventDefault();
      const result = onCreateGroup(newName);
      if (!result.ok) {
        setNewError(result.error);
        return;
      }
      setCreating(false);
      setNewName("");
      setNewError("");
    }
  };

  const onRenameKey = (groupId: string, e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      cancelRename(groupId);
    } else if (e.key === "Enter") {
      e.preventDefault();
      const err = onRenameGroup(groupId, renameDraft);
      if (err) setRenameError(err);
      else cancelRename(groupId);
    }
  };

  const off = (blocked: boolean) => (!editable || blocked ? "true" : undefined);

  return (
    <dialog
      ref={dialogRef}
      data-testid="regroup-dialog"
      className="regroup-dialog"
      aria-label={`Regroup ${variant.nounPlural}`}
      onCancel={(event) => {
        event.preventDefault();
        if (creating) {
          cancelCreate();
        } else if (renamingGroupId) {
          cancelRename(renamingGroupId);
        } else if (confirmingDeleteId) {
          cancelDelete(confirmingDeleteId);
        } else {
          onClose();
        }
      }}
      onPointerDown={(event) => {
        backdropDownRef.current = event.target === dialogRef.current;
      }}
      onPointerCancel={() => {
        backdropDownRef.current = false;
      }}
      onClick={(event) => {
        const shouldClose = backdropDownRef.current && event.target === dialogRef.current;
        backdropDownRef.current = false;
        if (shouldClose) onClose();
      }}
    >
      <div className="regroup-dialog__surface">
        <header className="regroup-dialog__header">
          <h2>Regroup {variant.nounPlural}</h2>
          <button
            type="button"
            className="board-button"
            data-testid="regroup-close"
            onClick={onClose}
          >
            Done
          </button>
        </header>

        <div className="regroup-dialog__status">
          <p className="board-notice" data-testid="layout-notice" role="status">
            {notice}
          </p>
          {status === "failed" && (
            <button type="button" className="board-button" data-testid="layout-retry" onClick={onRetryLayout}>
              Retry loading the layout
            </button>
          )}
          <p className="board-alert" data-testid="layout-save-error" role="alert">
            {saveError}
          </p>
        </div>

        <div className="board-edit">
          <AddCoinForm count={coinCount} groups={groupOptions} addCoin={addCoin} onAdded={onAdded} />
          <div className="board-edit__groups">
            {creating ? (
              <>
                <label htmlFor={newGroupId}>New group name</label>
                <input
                  id={newGroupId}
                  className="board-input"
                  data-testid="new-group-input"
                  value={newName}
                  maxLength={60}
                  autoFocus
                  onChange={(e) => setNewName(e.target.value)}
                  onKeyDown={onNewGroupKey}
                />
                <span className="coin-group__hint">Enter saves, Escape cancels</span>
                <p role="alert" className="board-alert" data-testid="new-group-error">
                  {newError}
                </p>
              </>
            ) : (
              <button
                ref={newGroupBtnRef}
                type="button"
                className="board-button"
                data-testid="new-group-button"
                aria-disabled={editable ? undefined : "true"}
                onClick={() => editable && setCreating(true)}
              >
                New group
              </button>
            )}
          </div>
          <p role="alert" className="board-alert" data-testid="board-action-error">
            {actionError}
          </p>
        </div>

        <div className="regroup-dialog__groups">
          {groups.map((group, position) => {
            const count = group.coins.length;
            const total = groups.length;
            const isRenaming = renamingGroupId === group.id;
            const isConfirmingDelete = confirmingDeleteId === group.id;
            const renameInputId = `${renameBaseId}-${group.id}`;
            return (
              <section key={group.id} className="regroup-dialog__group" data-testid={`regroup-group-${group.id}`}>
                <div className="regroup-dialog__group-header">
                  <h3
                    tabIndex={-1}
                    className="regroup-dialog__group-name"
                    data-testid={`regroup-group-heading-${group.id}`}
                  >
                    {group.name}
                  </h3>
                  <span className="coin-group__count">{countText(variant, count)}</span>
                  <div className="coin-group__controls">
                    <button
                      type="button"
                      className="board-button"
                      data-testid={`rename-group-${group.id}`}
                      aria-label={`Rename group ${group.name}`}
                      aria-disabled={off(false)}
                      onClick={() => {
                        if (!editable) return;
                        setRenameDraft(group.name);
                        setRenameError("");
                        setRenamingGroupId(group.id);
                      }}
                    >
                      Rename
                    </button>
                    <button
                      type="button"
                      className="board-button"
                      data-testid={`move-group-up-${group.id}`}
                      aria-label={`Move group ${group.name} up`}
                      aria-disabled={off(position === 0)}
                      onClick={() => editable && position > 0 && onMoveGroup(group.id, -1)}
                    >
                      Up
                    </button>
                    <button
                      type="button"
                      className="board-button"
                      data-testid={`move-group-down-${group.id}`}
                      aria-label={`Move group ${group.name} down`}
                      aria-disabled={off(position === total - 1)}
                      onClick={() => editable && position < total - 1 && onMoveGroup(group.id, 1)}
                    >
                      Down
                    </button>
                    {isConfirmingDelete ? (
                      <span className="coin-group__confirm" role="alert" data-testid={`delete-group-warning-${group.id}`}>
                        {`Its ${countText(variant, count)} will move to ${groupOptions[position === 0 ? 1 : position - 1]?.name ?? "another group"}.`}
                        <button
                          type="button"
                          className="board-button"
                          data-testid={`confirm-delete-group-${group.id}`}
                          aria-label={`Confirm deleting group ${group.name}`}
                          onClick={() => {
                            setConfirmingDeleteId(null);
                            onDeleteGroup(group.id);
                          }}
                        >
                          Confirm
                        </button>
                        <button
                          type="button"
                          className="board-button"
                          data-testid={`cancel-delete-group-${group.id}`}
                          aria-label={`Cancel deleting group ${group.name}`}
                          onClick={() => cancelDelete(group.id)}
                        >
                          Cancel
                        </button>
                      </span>
                    ) : (
                      <button
                        type="button"
                        className="board-button"
                        data-testid={`delete-group-${group.id}`}
                        aria-label={`Delete group ${group.name}`}
                        aria-disabled={off(total <= 1)}
                        onClick={() => {
                          if (!editable || total <= 1) return;
                          if (count > 0) setConfirmingDeleteId(group.id);
                          else onDeleteGroup(group.id);
                        }}
                      >
                        Delete
                      </button>
                    )}
                  </div>
                </div>

                {isRenaming && (
                  <div className="coin-group__rename">
                    <label htmlFor={renameInputId} className="visually-hidden">
                      {`New name for group ${group.name}`}
                    </label>
                    <input
                      id={renameInputId}
                      ref={renameInputRef}
                      className="board-input"
                      data-testid={`rename-input-${group.id}`}
                      value={renameDraft}
                      maxLength={60}
                      onChange={(e) => setRenameDraft(e.target.value)}
                      onKeyDown={(e) => onRenameKey(group.id, e)}
                    />
                    <span className="coin-group__hint">Enter saves, Escape cancels</span>
                    <p role="alert" className="board-alert" data-testid={`rename-error-${group.id}`}>
                      {renameError}
                    </p>
                  </div>
                )}

                {count === 0 ? (
                  <p className="coin-group__empty">No {variant.nounPlural} in this group yet.</p>
                ) : (
                  <ul className="regroup-dialog__coins">
                    {group.coins.map((symbol, index) => (
                      <li key={symbol} className="regroup-dialog__coin-row">
                        <span className="regroup-dialog__coin-symbol">{symbol}</span>
                        <CoinActions
                          symbol={symbol}
                          groupId={group.id}
                          groupName={group.name}
                          groups={groupOptions}
                          isFirst={index === 0}
                          isLast={index === count - 1}
                          disabled={!editable}
                          onMove={(delta) => onMoveCoin(symbol, delta)}
                          onMoveToGroup={(id) => onMoveCoinToGroup(symbol, id)}
                          onRemove={() => onRemoveCoin(symbol)}
                        />
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            );
          })}
        </div>
      </div>
    </dialog>
  );
}
