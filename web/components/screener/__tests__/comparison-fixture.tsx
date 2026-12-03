import { render as testingRender, type RenderOptions } from "@testing-library/react";
import type { ReactNode } from "react";
import { ChartMarkersProvider } from "@/components/chart/ChartMarkersProvider";

/** Keep the production mutation authority mounted; API failures remain real visible state. */
export function render(ui: ReactNode, options?: RenderOptions) {
  return testingRender(ui, { ...options, wrapper: ChartMarkersProvider });
}
