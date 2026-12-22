export interface Zone {
  zoneId: string;
  name: string;
  zoneType: "PARKING_SLOT" | "NO_PARKING" | "TRAFFIC";
  polygon: number[][];
}

export interface Camera {
  cameraId: string;
  name: string;
  sourceUri: string;
  enabled: boolean;
  zones: Zone[];
}

export interface LiveSlot {
  zoneId: string;
  name: string;
  zoneType: "PARKING_SLOT" | "NO_PARKING";
  state: "OCCUPIED" | "VACANT" | "UNKNOWN" | "NO_PARKING";
  occupied: boolean;
  violationActive: boolean;
  timestamp: string | null;
}

export interface Congestion {
  vehicleCount: number;
  vehiclesPerMinute: number;
  congestionLevel: "LOW" | "MODERATE" | "HEAVY";
  timestamp: string | null;
}

export interface LiveCamera {
  cameraId: string;
  cameraName: string;
  activeVehicles: number;
  slots: LiveSlot[];
  congestion: Congestion;
}

export interface LiveSnapshot {
  cameras: LiveCamera[];
  updatedAt: string;
}

export interface Violation {
  eventId: string;
  cameraId: string;
  zoneId: string;
  trackId: string;
  violationType: string;
  detectedAt: string;
  dwellSeconds: number;
  payload: Record<string, unknown>;
}

export interface TelemetryEvent {
  event_id: string;
  event_type: string;
  camera_id: string;
  timestamp: string;
  zone_id?: string;
  state?: "OCCUPIED" | "VACANT";
  occupied?: boolean;
  vehicle_count?: number;
  vehicles_per_minute?: number;
  congestion_level?: "LOW" | "MODERATE" | "HEAVY";
  track_id?: string;
  violation_type?: string;
  dwell_seconds?: number;
}

export interface ChartPoint {
  time: string;
  [cameraId: string]: string | number;
}
