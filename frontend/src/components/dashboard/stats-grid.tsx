import { CloudUpload, ScanLine, ShieldAlert, ShieldCheck } from "lucide-react";
import type { DashboardData } from "@/types/dashboard";
import s from "./dashboard.module.css";

export default function StatsGrid({ stats }: { stats: DashboardData }) {
  const summary = [
    { label: "Uploads", value: stats.total_uploads, icon: CloudUpload },
    { label: "Detections", value: stats.total_predictions, icon: ScanLine },
    { label: "Predicted fake", value: stats.fake_images, icon: ShieldAlert },
    { label: "Predicted real", value: stats.real_images, icon: ShieldCheck },
  ];
  return (
    <section className={s.stats} aria-label="Your statistics">
      {summary.map(({ label, value, icon: Icon }) => (
        <div key={label}>
          <i>
            <Icon size={23} />
          </i>
          <div>
            {label}
            <b>{value}</b>
          </div>
        </div>
      ))}
    </section>
  );
}
