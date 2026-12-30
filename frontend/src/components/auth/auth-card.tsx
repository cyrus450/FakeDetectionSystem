import styles from "./auth.module.css";

interface Props {
  title: string;
  subtitle: string;
  children: React.ReactNode;
  footer: React.ReactNode;
}

export default function AuthCard({ title, subtitle, children, footer }: Props) {
  return (
    <section className={styles.card} aria-labelledby="auth-title">
      <header>
        <h1 id="auth-title">{title}</h1>
        <p>{subtitle}</p>
      </header>
      {children}
      <p className={styles.footer}>{footer}</p>
    </section>
  );
}
