import { type ReactNode } from "react";

type Service = {service_id: string; name: string; urls: string[]; url: string; instance_count: number};
type Props = {
  services: Service[]; registry: string; checkedAt: number | null;
  lastSuccess: number | null; leaseTTL: number | null;
  refreshing: boolean; onRefresh: () => void;
};

const names = ["Portfolio builder", "Performance", "Risk analysis", "Stock correlation", "Diversification"];
const clock = (value: number) => new Date(value).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit", second: "2-digit"});

function State({tone, children}: {tone: string; children: ReactNode}) {
  return <span className={`system-state ${tone}`}><i aria-hidden="true" />{children}</span>;
}

export default function SystemAvailability({services, registry, checkedAt, lastSuccess, leaseTTL, refreshing, onRefresh}: Props) {
  const known = registry === "primary" || registry === "backup";
  const instances = services.reduce((total, service) => total + service.instance_count, 0);
  return <section className="system-availability" aria-labelledby="system-title">
    <div className="system-heading"><div><h2 id="system-title">System availability</h2></div>
      <div className="system-refresh"><span>{checkedAt ? `Checked ${clock(checkedAt)}` : "Waiting for discovery"}</span><button type="button" className="text-button" disabled={refreshing} onClick={onRefresh}>{refreshing ? "Checking…" : "Refresh status"}</button></div>
    </div>
    <div className="system-route" aria-label="Current discovery route">
      <span>Web consumer</span><span aria-hidden="true">→</span>
      <strong>{registry === "backup" ? "Backup registry" : registry === "primary" ? "Primary registry" : registry === "connecting" ? "Connecting to registry" : "Discovery unavailable"}</strong><span aria-hidden="true">→</span>
      <span>{known ? `${services.length} of 5 services registered · ${instances} ${instances === 1 ? "instance" : "instances"}` : "Service availability unknown"}</span>
    </div>
    <div className="system-registries">
      <span>Primary <State tone={registry === "primary" ? "good" : registry === "backup" || registry === "unavailable" ? "warning" : "unknown"}>{registry === "primary" ? "Serving discovery" : registry === "backup" || registry === "unavailable" ? "Did not answer successfully" : "Connecting"}</State></span>
      <span>Backup <State tone={registry === "backup" ? "good" : registry === "unavailable" ? "warning" : "unknown"}>{registry === "backup" ? "Serving discovery · failover active" : registry === "unavailable" ? "Did not answer successfully" : "Standby · not checked"}</State></span>
    </div>
    <ul className="system-services" aria-label="Registration status of all five services">{names.map((name, index) => {
      const id = `s${index + 1}`, service = services.find(item => item.service_id === id);
      return <li key={id}><span className="system-service-id">{id.toUpperCase()}</span><span className="system-service-name">{name}</span><State tone={!known ? "unknown" : service ? "good" : "warning"}>{!known ? "Unknown" : service ? "Registered" : "Not registered"}</State><span className="system-instance-count">{known && service ? `${service.instance_count} ${service.instance_count === 1 ? "instance" : "instances"}` : "—"}</span></li>;
    })}</ul>
    <p className="system-context" role="status">{registry === "backup" ? "Primary discovery failed; the consumer has automatically switched to the backup." : registry === "unavailable" ? `Neither registry returned a usable response. This does not establish that the analytical services have stopped.${lastSuccess ? ` Last successful discovery: ${clock(lastSuccess)}.` : ""}` : registry === "connecting" ? "Connecting to the service directory…" : "The consumer uses the primary registry and automatically tries the backup if discovery fails."}</p>
    <details className="system-details"><summary>Endpoints & recovery policy</summary>
      <p>Discovery refreshes every 5 seconds. {leaseTTL ? `Registrations expire after ${leaseTTL} seconds without renewal.` : "Registrations expire when their heartbeat lease ends."} A registration confirms a current lease, not the health of every calculation. The standby registry is only checked when primary discovery fails.</p>
      <p>The arrows show discovery. Analyses go directly from the browser to an independent service; they do not pass through the registry. Accepted jobs are stored before acknowledgment and can be recovered after a worker failure.</p>
      {known && services.length > 0 && <ul>{services.map(service => <li key={service.service_id}><strong>{service.service_id.toUpperCase()}</strong><span>{(service.urls ?? [service.url]).map(url => <a key={url} href={url} target="_blank" rel="noreferrer">{url}<span className="sr-only"> (opens in a new tab)</span></a>)}</span></li>)}</ul>}
    </details>
  </section>;
}
