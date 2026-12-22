import { Client, type IMessage } from "@stomp/stompjs";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type {
  Camera,
  ChartPoint,
  LiveCamera,
  LiveSnapshot,
  TelemetryEvent,
  Violation,
} from "./types";

const PALETTE = ["#64d7a0", "#78a9ff", "#f6b84a", "#d18cff", "#62d6d0"];

async function fetchJson<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) {
    throw new Error(`${path} returned ${response.status}`);
  }
  return response.json() as Promise<T>;
}

function formatTime(value: string | null | undefined): string {
  if (!value) return "Waiting for data";
  return new Intl.DateTimeFormat(undefined, {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).format(new Date(value));
}

function applyEvent(
  snapshot: LiveSnapshot | null,
  event: TelemetryEvent,
): LiveSnapshot | null {
  if (!snapshot) return snapshot;
  const cameras = snapshot.cameras.map((camera): LiveCamera => {
    if (camera.cameraId !== event.camera_id) return camera;
    if (event.event_type === "SLOT_STATE_CHANGED" && event.zone_id && event.state) {
      return {
        ...camera,
        slots: camera.slots.map((slot) =>
          slot.zoneId === event.zone_id
            ? {
                ...slot,
                state: event.state!,
                occupied: event.state === "OCCUPIED",
                timestamp: event.timestamp,
              }
            : slot,
        ),
      };
    }
    if (event.event_type === "CONGESTION_METRIC") {
      return {
        ...camera,
        congestion: {
          vehicleCount: event.vehicle_count ?? 0,
          vehiclesPerMinute: event.vehicles_per_minute ?? 0,
          congestionLevel: event.congestion_level ?? "LOW",
          timestamp: event.timestamp,
        },
      };
    }
    if (event.event_type === "VIOLATION_DETECTED" && event.zone_id) {
      return {
        ...camera,
        slots: camera.slots.map((slot) =>
          slot.zoneId === event.zone_id ? { ...slot, violationActive: true } : slot,
        ),
      };
    }
    if (event.event_type === "VEHICLE_DETECTED") {
      return { ...camera, activeVehicles: camera.activeVehicles + 1 };
    }
    return camera;
  });
  return { ...snapshot, cameras, updatedAt: event.timestamp };
}

function upsertChartPoint(
  previous: ChartPoint[],
  event: TelemetryEvent,
): ChartPoint[] {
  const point: ChartPoint = {
    time: formatTime(event.timestamp),
    [event.camera_id]: event.vehicles_per_minute ?? 0,
  };
  return [...previous, point].slice(-30);
}

function App() {
  const [cameras, setCameras] = useState<Camera[]>([]);
  const [snapshot, setSnapshot] = useState<LiveSnapshot | null>(null);
  const [violations, setViolations] = useState<Violation[]>([]);
  const [chartData, setChartData] = useState<ChartPoint[]>([]);
  const [connected, setConnected] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<string | null>(null);

  useEffect(() => {
    let disposed = false;
    const hydrate = async () => {
      try {
        const [cameraData, liveData, violationData] = await Promise.all([
          fetchJson<Camera[]>("/api/v1/cameras"),
          fetchJson<LiveSnapshot>("/api/v1/state/live"),
          fetchJson<Violation[]>("/api/v1/violations"),
        ]);
        if (disposed) return;
        setCameras(cameraData);
        setSnapshot(liveData);
        setViolations(violationData);
        setLastUpdated(liveData.updatedAt);
        setError(null);
      } catch (reason) {
        if (!disposed) {
          setError(reason instanceof Error ? reason.message : "Unable to load telemetry");
        }
      } finally {
        if (!disposed) setLoading(false);
      }
    };

    void hydrate();
    const refreshTimer = window.setInterval(() => void hydrate(), 15_000);
    return () => {
      disposed = true;
      window.clearInterval(refreshTimer);
    };
  }, []);

  useEffect(() => {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const client = new Client({
      brokerURL: `${protocol}//${window.location.host}/ws/telemetry`,
      reconnectDelay: 2_000,
      heartbeatIncoming: 10_000,
      heartbeatOutgoing: 10_000,
      onConnect: () => {
        setConnected(true);
        setError(null);
        client.subscribe("/topic/live-updates", (message: IMessage) => {
          try {
            const event = JSON.parse(message.body) as TelemetryEvent;
            setSnapshot((current) => applyEvent(current, event));
            setLastUpdated(event.timestamp);
            if (event.event_type === "CONGESTION_METRIC") {
              setChartData((current) => upsertChartPoint(current, event));
            }
            if (event.event_type === "VIOLATION_DETECTED") {
              setViolations((current) => [
                {
                  eventId: event.event_id,
                  cameraId: event.camera_id,
                  zoneId: event.zone_id ?? "unknown",
                  trackId: event.track_id ?? "unknown",
                  violationType: event.violation_type ?? "PARKING_VIOLATION",
                  detectedAt: event.timestamp,
                  dwellSeconds: event.dwell_seconds ?? 0,
                  payload: {},
                },
                ...current.filter((item) => item.eventId !== event.event_id),
              ].slice(0, 100));
            }
          } catch (reason) {
            setError(
              reason instanceof Error
                ? `Invalid live event: ${reason.message}`
                : "Invalid live event",
            );
          }
        });
      },
      onWebSocketClose: () => setConnected(false),
      onWebSocketError: () => setConnected(false),
      onStompError: (frame) => {
        setConnected(false);
        setError(frame.headers.message ?? "Telemetry WebSocket reported an error");
      },
    });
    client.activate();
    return () => {
      setConnected(false);
      void client.deactivate();
    };
  }, []);

  const totals = useMemo(() => {
    const slots = snapshot?.cameras.flatMap((camera) =>
      camera.slots.filter((slot) => slot.zoneType === "PARKING_SLOT"),
    ) ?? [];
    const occupied = slots.filter((slot) => slot.occupied).length;
    const activeViolations =
      snapshot?.cameras.flatMap((camera) => camera.slots).filter((slot) => slot.violationActive)
        .length ?? 0;
    return {
      slots: slots.length,
      occupied,
      available: slots.length - occupied,
      activeViolations,
    };
  }, [snapshot]);

  const chartCameras = useMemo(() => {
    const byId = new Map(cameras.map((camera) => [camera.cameraId, camera.name]));
    return [...byId.entries()];
  }, [cameras]);

  useEffect(() => {
    if (!snapshot || chartData.length > 0) return;
    const initial: ChartPoint = { time: formatTime(snapshot.updatedAt) };
    for (const camera of snapshot.cameras) {
      initial[camera.cameraId] = camera.congestion.vehiclesPerMinute;
    }
    setChartData([initial]);
  }, [snapshot, chartData.length]);

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="/" aria-label="LotSight home">
          <span className="brand-mark">L</span>
          <span>lotsight<span className="brand-dot">.</span></span>
        </a>
        <div className="sidebar-label">MONITORING</div>
        <div className="nav-item nav-active"><span className="nav-icon">◫</span>Live overview</div>
        <div className="sidebar-spacer" />
        <div className="system-card">
          <span className="system-indicator" />
          <div><strong>Local system</strong><small>Telemetry pipeline</small></div>
        </div>
        <div className="sidebar-foot">VISION · TRAFFIC · PARKING</div>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div>
            <div className="eyebrow">OPERATIONS CENTER <span className="eyebrow-line" /></div>
            <h1>Live overview</h1>
          </div>
          <div className="topbar-right">
            <div className={`connection-pill ${connected ? "is-connected" : ""}`}>
              <span className="connection-dot" />
              {connected ? "Live connection" : "Reconnecting"}
            </div>
            <div className="last-updated">Updated {formatTime(lastUpdated)}</div>
          </div>
        </header>

        {error && <div className="error-banner" role="alert">{error}</div>}

        <section className="kpi-grid" aria-label="Parking summary">
          <KpiCard label="Total parking slots" value={totals.slots} detail={`${cameras.length} camera feeds`} accent="blue" icon="▦" />
          <KpiCard label="Occupied" value={totals.occupied} detail={`${totals.slots ? Math.round((totals.occupied / totals.slots) * 100) : 0}% utilization`} accent="red" icon="◉" />
          <KpiCard label="Available" value={totals.available} detail="Ready to park" accent="green" icon="✓" />
          <KpiCard label="Active violations" value={totals.activeViolations} detail={`${violations.length} recent alerts`} accent="amber" icon="!" />
        </section>

        <section className="content-grid">
          <article className="panel parking-panel">
            <PanelHeading
              eyebrow="PARKING INVENTORY"
              title="Lot occupancy"
              trailing={<span className="live-label"><i /> LIVE</span>}
            />
            {loading && !snapshot ? (
              <div className="empty-state">Connecting to telemetry services…</div>
            ) : (
              <div className="camera-list">
                {snapshot?.cameras.map((camera) => {
                  const config = cameras.find((item) => item.cameraId === camera.cameraId);
                  return (
                    <div className="camera-section" key={camera.cameraId}>
                      <div className="camera-heading">
                        <div className="camera-symbol">⌖</div>
                        <div><strong>{camera.cameraName}</strong><small>{camera.cameraId}</small></div>
                        <span className={`traffic-tag traffic-${camera.congestion.congestionLevel.toLowerCase()}`}>
                          {camera.congestion.congestionLevel}
                        </span>
                      </div>
                      <div className="slot-grid">
                        {camera.slots.map((slot) => (
                          <SlotCard key={slot.zoneId} slot={slot} />
                        ))}
                      </div>
                      {config?.zones.some((zone) => zone.zoneType === "TRAFFIC") && (
                        <div className="intersection-note">
                          <span className="intersection-dot" />
                          Intersection monitored · {camera.activeVehicles} active tracks
                        </div>
                      )}
                    </div>
                  );
                })}
                {!loading && snapshot?.cameras.length === 0 && (
                  <div className="empty-state">No cameras are configured.</div>
                )}
              </div>
            )}
            <div className="legend">
              <span><i className="legend-free" />Available</span>
              <span><i className="legend-occupied" />Occupied</span>
              <span><i className="legend-violation" />No-parking zone</span>
            </div>
          </article>

          <article className="panel chart-panel">
            <PanelHeading
              eyebrow="ROAD NETWORK"
              title="Traffic flow"
              trailing={<span className="chart-unit">VEHICLES / MIN</span>}
            />
            <div className="chart-summary">
              <strong>
                {snapshot?.cameras.reduce(
                  (sum, camera) => sum + camera.congestion.vehiclesPerMinute,
                  0,
                ) ?? 0}
              </strong>
              <span>across monitored cameras</span>
            </div>
            <div className="chart-container">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                  <defs>
                    {chartCameras.map(([cameraId], index) => (
                      <linearGradient id={`gradient-${cameraId}`} key={cameraId} x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor={PALETTE[index % PALETTE.length]} stopOpacity={0.25} />
                        <stop offset="95%" stopColor={PALETTE[index % PALETTE.length]} stopOpacity={0} />
                      </linearGradient>
                    ))}
                  </defs>
                  <CartesianGrid stroke="#202c38" strokeDasharray="3 5" vertical={false} />
                  <XAxis dataKey="time" axisLine={false} tickLine={false} tick={{ fill: "#718096", fontSize: 10 }} minTickGap={24} />
                  <YAxis axisLine={false} tickLine={false} tick={{ fill: "#718096", fontSize: 10 }} />
                  <Tooltip
                    contentStyle={{ background: "#101821", border: "1px solid #293644", borderRadius: 10, color: "#e5edf4" }}
                    labelStyle={{ color: "#8493a3" }}
                  />
                  {chartCameras.map(([cameraId, name], index) => (
                    <Area
                      key={cameraId}
                      type="monotone"
                      dataKey={cameraId}
                      name={name}
                      stroke={PALETTE[index % PALETTE.length]}
                      strokeWidth={2}
                      fill={`url(#gradient-${cameraId})`}
                      connectNulls
                      isAnimationActive={false}
                    />
                  ))}
                </AreaChart>
              </ResponsiveContainer>
            </div>
            <div className="chart-legend">
              {chartCameras.map(([cameraId, name], index) => (
                <span key={cameraId}><i style={{ background: PALETTE[index % PALETTE.length] }} />{name}</span>
              ))}
            </div>
          </article>

          <article className="panel alerts-panel">
            <PanelHeading
              eyebrow="ENFORCEMENT"
              title="Violation alerts"
              trailing={<span className="alert-count">{violations.length} recent</span>}
            />
            <div className="alerts-list">
              {violations.slice(0, 8).map((violation) => (
                <div className="alert-row" key={violation.eventId}>
                  <div className="alert-icon">!</div>
                  <div className="alert-copy">
                    <strong>No-parking dwell detected</strong>
                    <span>{violation.cameraId} · {violation.zoneId}</span>
                  </div>
                  <div className="alert-time">{formatTime(violation.detectedAt)}</div>
                </div>
              ))}
              {violations.length === 0 && (
                <div className="empty-state">No violations reported yet. Mock events arrive shortly after startup.</div>
              )}
            </div>
            <div className="alert-footer">Latest events are stored in PostgreSQL</div>
          </article>
        </section>
        <footer className="page-footer">
          <span>LotSight telemetry</span>
          <span>Kafka · Redis · PostgreSQL</span>
        </footer>
      </section>
    </main>
  );
}

function KpiCard({
  label,
  value,
  detail,
  accent,
  icon,
}: {
  label: string;
  value: number;
  detail: string;
  accent: string;
  icon: string;
}) {
  return (
    <article className={`kpi-card kpi-${accent}`}>
      <div className="kpi-top"><span>{label}</span><i>{icon}</i></div>
      <strong>{value.toString().padStart(2, "0")}</strong>
      <small>{detail}</small>
    </article>
  );
}

function PanelHeading({
  eyebrow,
  title,
  trailing,
}: {
  eyebrow: string;
  title: string;
  trailing?: ReactNode;
}) {
  return (
    <div className="panel-heading">
      <div><div className="eyebrow">{eyebrow}</div><h2>{title}</h2></div>
      {trailing}
    </div>
  );
}

function SlotCard({ slot }: { slot: LiveCamera["slots"][number] }) {
  const isNoParking = slot.zoneType === "NO_PARKING";
  const status = slot.violationActive
    ? "violation"
    : isNoParking
      ? "restricted"
      : slot.state === "UNKNOWN"
        ? "unknown"
        : slot.occupied
          ? "occupied"
          : "available";
  const label = slot.violationActive
    ? "ILLEGAL"
    : isNoParking
      ? "NO PARKING"
      : slot.state === "UNKNOWN"
        ? "WAITING"
        : slot.occupied
          ? "OCCUPIED"
          : "AVAILABLE";
  return (
    <div className={`slot-card slot-${status}`}>
      <div className="slot-topline"><span className="slot-indicator" />{label}</div>
      <strong>{slot.name}</strong>
      <small>{slot.zoneId}</small>
    </div>
  );
}

export default App;
