/** Global exact-instant user state, independent of chart/layout availability. */
export interface ChartMarker {
  id: string;
  /** Canonical UTC ISO timestamp, exactly millisecond precision. */
  timestamp: string;
  label: string | null;
}

export interface ChartMarkerCollection {
  revision: number;
  markers: ChartMarker[];
}

export interface ChartMarkerCreate {
  revision: number;
  wall_time: string;
  zone: "Europe/Brussels" | "UTC";
  fold?: 0 | 1;
  label?: string;
}

export interface ChartMarkerTimeChoice {
  fold: 0 | 1;
  offset_minutes: number;
  timestamp: string;
}

export interface ChartMarkerFieldError {
  loc?: (string | number)[];
  msg?: string;
  type?: string;
}

