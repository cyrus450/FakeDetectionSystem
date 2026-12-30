import { Activity, BrainCircuit, Database, Server, ShieldCheck } from "lucide-react";
import type { DashboardData } from "@/types/dashboard";
import { LocalDate } from "./detection-table";
import s from "./dashboard.module.css";

export default function StatusPanel({ status }: { status: DashboardData["system_status"] }) {
  const backend = status.backend === "Online";
  const database = status.database === "Connected";
  const engine = status.detection_engine === "Running";
  const healthy = backend && database && engine;
  const services = [
    { name: "Backend API", value: status.backend, icon: Server, ok: backend },
    { name: "Database", value: status.database, icon: Database, ok: database },
    {
      name: "AI models",
      value: `${status.models_loaded} of ${status.total_models} loaded`,
      icon: BrainCircuit,
      ok: status.models_loaded === status.total_models,
    },
    { name: "Detection engine", value: status.detection_engine, icon: Activity, ok: engine },
    {
      name: "Platform health",
      value: healthy ? "Operational" : "Needs attention",
      icon: ShieldCheck,
      ok: healthy,
    },
  ];
  return (
    <section aria-labelledby="status-heading">
      <div className={s.sectionTitle}>
        <h3 id="status-heading">Platform status</h3>
        <span className={s.muted}>
          Last updated <LocalDate value={status.last_updated} />
        </span>
      </div>
      <div className={s.status}>
        {services.map(({ name, value, icon: Icon, ok }) => (
          <div key={name}>
            <Icon size={19} />
            <span>
              {name}
              <b data-ok={ok}>{value}</b>
            </span>
          </div>
        ))}
      </div>
    </section>
  );
}
