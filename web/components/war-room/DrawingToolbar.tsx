"use client";

import React, { useState } from "react";
import type { DrawingKind, StudySummary } from "@/lib/api/observations";

export type DrawingTool = "select" | DrawingKind;

const STUDY_SLUG_RE = /^[a-z0-9][a-z0-9_-]{0,63}$/;
const TOOLS: ReadonlyArray<{ id: DrawingTool; label: string; ariaLabel: string }> = [
  { id: "select", label: "Select", ariaLabel: "Select and move drawing" },
  { id: "line", label: "Line", ariaLabel: "Draw line through two points" },
  { id: "vline", label: "Date line", ariaLabel: "Draw vertical date line" },
  { id: "text", label: "Text", ariaLabel: "Add text note" },
  { id: "ellipse", label: "Ellipse", ariaLabel: "Draw ellipse" },
  { id: "price_range", label: "Price range", ariaLabel: "Draw price range" },
];

export interface DrawingToolbarProps {
  activeTool: DrawingTool;
  onSelectTool: (tool: DrawingTool) => void;
  study: string;
  studies: readonly StudySummary[];
  onSwitchStudy: (study: string) => void;
  canUndo: boolean;
  canRedo: boolean;
  hasSelection: boolean;
  hidden: boolean;
  unsavedCount: number;
  onUndo: () => void;
  onRedo: () => void;
  onDeleteSelected: () => void;
  onToggleHidden: () => void;
}

export function DrawingToolbar({
  activeTool, onSelectTool, study, studies, onSwitchStudy,
  canUndo, canRedo, hasSelection, hidden, unsavedCount,
  onUndo, onRedo, onDeleteSelected, onToggleHidden,
}: DrawingToolbarProps) {
  const [creatingStudy, setCreatingStudy] = useState(false);
  const [newStudyInput, setNewStudyInput] = useState("");
  const [slugError, setSlugError] = useState<string | null>(null);

  const studyNames = studies.some((s) => s.study === study)
    ? studies.map((s) => s.study)
    : [study, ...studies.map((s) => s.study)];

  const handleCreateStudy = (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = newStudyInput.trim().toLowerCase();
    if (!STUDY_SLUG_RE.test(cleaned)) {
      setSlugError("Use lowercase letters, numbers, hyphens, or underscores (1 to 64 chars).");
      return;
    }
    setSlugError(null);
    setNewStudyInput("");
    setCreatingStudy(false);
    onSwitchStudy(cleaned);
  };

  return (
    <div className="wr-drawing-toolbar" role="toolbar" aria-label="Chart drawing tools" data-testid="wr-drawing-toolbar">
      <div className="wr-drawing-toolbar__group" role="group" aria-label="Drawing shapes">
        {TOOLS.map((tool) => (
          <button
            key={tool.id}
            type="button"
            className="wr-drawing-btn"
            aria-label={tool.ariaLabel}
            aria-pressed={activeTool === tool.id}
            data-testid={`wr-tool-${tool.id}`}
            onClick={() => onSelectTool(tool.id)}
          >
            {tool.label}
          </button>
        ))}
      </div>

      <span className="wr-drawing-toolbar__sep" aria-hidden="true" />

      <div className="wr-drawing-toolbar__group" role="group" aria-label="Drawing actions">
        <button type="button" className="wr-drawing-btn" aria-label="Undo last drawing change" data-testid="wr-action-undo" disabled={!canUndo} onClick={onUndo}>Undo</button>
        <button type="button" className="wr-drawing-btn" aria-label="Redo drawing change" data-testid="wr-action-redo" disabled={!canRedo} onClick={onRedo}>Redo</button>
        <button type="button" className="wr-drawing-btn" aria-label="Delete selected drawing" data-testid="wr-action-delete" disabled={!hasSelection} onClick={onDeleteSelected}>Delete</button>
        <button type="button" className="wr-drawing-btn" aria-label={hidden ? "Show drawings" : "Hide drawings"} aria-pressed={hidden} data-testid="wr-action-toggle-visibility" onClick={onToggleHidden}>
          {hidden ? "Show" : "Hide"}
        </button>
      </div>

      <span className="wr-drawing-toolbar__sep" aria-hidden="true" />

      <div className="wr-drawing-toolbar__group" role="group" aria-label="Study selection">
        <label className="wr-drawing-field">
          <span>Study</span>
          <select className="wr-drawing-select" aria-label="Active study" data-owner-note="true" data-testid="wr-study-select" value={study} onChange={(e) => onSwitchStudy(e.target.value)}>
            {studyNames.map((name) => <option key={name} value={name}>{name}</option>)}
          </select>
        </label>

        {!creatingStudy ? (
          <button type="button" className="wr-drawing-btn" aria-label="Create new study" data-testid="wr-study-new-btn" onClick={() => { setSlugError(null); setCreatingStudy(true); }}>
            New study
          </button>
        ) : (
          <form className="wr-drawing-toolbar__group" onSubmit={handleCreateStudy}>
            <input type="text" className="wr-drawing-input" aria-label="New study name" data-owner-note="true" data-testid="wr-study-new-input" placeholder="study-name" maxLength={64} value={newStudyInput} onChange={(e) => setNewStudyInput(e.target.value)} />
            <button type="submit" className="wr-drawing-btn" aria-label="Open new study" data-testid="wr-study-new-confirm">Open</button>
            <button type="button" className="wr-drawing-btn" aria-label="Cancel new study" data-testid="wr-study-new-cancel" onClick={() => { setCreatingStudy(false); setSlugError(null); }}>Cancel</button>
          </form>
        )}

        {slugError && <span className="wr-drawing-error-text" role="alert" data-testid="wr-study-slug-error">{slugError}</span>}
        {unsavedCount > 0 && <span className="wr-drawing-unsaved-tag" data-testid="wr-toolbar-unsaved-count">Not saved: {unsavedCount}</span>}
      </div>

      <span className="sr-only">
        Hold Alt while placing or moving a point to snap to bars. Press Escape to stop. Press Delete to remove the selected drawing.
      </span>
    </div>
  );
}
