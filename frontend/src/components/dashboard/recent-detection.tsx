import Link from "next/link";
import { ArrowRight } from "lucide-react";
import type { DashboardDetection } from "@/types/dashboard";
import DetectionTable from "./detection-table";
import s from "./dashboard.module.css";

export default function RecentDetection({ detections }: { detections: DashboardDetection[] }) {
  return (
    <section aria-labelledby="recent-heading">
      <div className={s.sectionTitle}>
        <h3 id="recent-heading">Recent detections</h3>
        <Link href="/history" className={s.link}>
          View all <ArrowRight size={16} />
        </Link>
      </div>
      <DetectionTable detections={detections} />
    </section>
  );
}
