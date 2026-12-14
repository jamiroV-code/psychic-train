"use client";

// Key list (UI spec 8.7): only the keys registered now, and the "Single-key shortcuts" switch, on by default and
// remembered on this device, so single keys can be turned off (SC 2.1.4).
import { useSyncExternalStore } from "react";
import { Drawer } from "@/components/pair-trading/shared/Drawer";
import { keyLabel, type Keymap } from "@/lib/pair-trading/keymap";

const isMac = () => typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform);

export function KeyList({ keymap, open, onOpenChange }: {
  keymap: Keymap; open: boolean; onOpenChange: (open: boolean) => void;
}) {
  const bindings = useSyncExternalStore(keymap.subscribe, keymap.bindings, keymap.bindings);
  const single = useSyncExternalStore(keymap.subscribe, keymap.singleKeysOn, () => true);
  const mac = isMac();
  return (
    <Drawer open={open} onOpenChange={onOpenChange} title="Keys" size="center" testId="pt-key-list">
      <label className="pt-key-switch">
        <input type="checkbox" role="switch" checked={single} aria-checked={single}
               data-testid="pt-single-keys" onChange={(e) => keymap.setSingleKeys(e.target.checked)} />
        Single-key shortcuts
      </label>
      <table className="pt-table" data-testid="pt-key-table">
        <thead>
          <tr><th scope="col">Key</th><th scope="col">Action</th></tr>
        </thead>
        <tbody>
          {bindings.map((b) => (
            <tr key={`${b.keys}-${b.label}`} data-single={b.keys.startsWith("mod+") ? "false" : "true"}>
              <td><kbd>{keyLabel(b.keys, mac)}</kbd></td>
              <td>{b.label}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="pt-meta">Single keys do nothing while a text field or a dialog has focus.</p>
    </Drawer>
  );
}
