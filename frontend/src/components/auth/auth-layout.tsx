import { ShieldCheck } from "lucide-react";
import Hologram from "./hologram";
import styles from "./auth.module.css";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <main className={styles.scene}>
      <div className={styles.ambient} aria-hidden="true" />
      <div className={styles.layout}>
        <div className={styles.brand}>
          <ShieldCheck aria-hidden="true" stroke="url(#shield)" strokeWidth={1.7}>
            <defs>
              <linearGradient id="shield" x2="0.75" y2="1">
                <stop stopColor="#57f5ff" />
                <stop offset=".49" stopColor="#44a6ff" />
                <stop offset="1" stopColor="#a177ff" />
              </linearGradient>
            </defs>
          </ShieldCheck>
          <div>
            Multi-Modal AI<span>Fake Detection System</span>
          </div>
        </div>

        <Hologram />
        {children}
      </div>
    </main>
  );
}
