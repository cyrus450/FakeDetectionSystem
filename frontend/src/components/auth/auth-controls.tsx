import { ArrowRight, CircleAlert, LoaderCircle, type LucideIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import styles from "./auth.module.css";

type FieldProps = React.ComponentProps<typeof Input> & {
  label: string;
  icon: LucideIcon;
};

export function AuthField({ label, icon: Icon, ...props }: FieldProps) {
  return (
    <label className={styles.field}>
      {label}
      <span>
        <Icon size={19} strokeWidth={1.75} aria-hidden="true" />
        <Input {...props} />
      </span>
    </label>
  );
}

export function AuthError({ message }: { message: string }) {
  return (
    <div role="alert" className={styles.error}>
      <CircleAlert size={18} aria-hidden="true" />
      {message}
    </div>
  );
}

function attract(event: React.PointerEvent<HTMLButtonElement>) {
  if (event.pointerType !== "mouse" || window.matchMedia("(prefers-reduced-motion: reduce)").matches)
    return;
  const button = event.currentTarget;
  const bounds = button.getBoundingClientRect();
  button.style.setProperty("--attract", ((event.clientX - bounds.left) / bounds.width - 0.5) * 6 + "px");
}

function ripple(event: React.PointerEvent<HTMLButtonElement>) {
  if (event.button !== 0 || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const button = event.currentTarget;
  const bounds = button.getBoundingClientRect();
  const wave = button.querySelector("span");
  if (!wave) return;
  wave.style.left = `${event.clientX - bounds.left}px`;
  wave.style.top = `${event.clientY - bounds.top}px`;
  wave.animate(
    [
      { scale: 0, opacity: 0.48 },
      { scale: 1, opacity: 0 },
    ],
    { duration: 550, easing: "ease-out" },
  );
}

export function AuthSubmit({ loading, children }: { loading: boolean; children: string }) {
  return (
    <Button
      type="submit"
      variant="ghost"
      className={styles.submit}
      disabled={loading}
      aria-busy={loading}
      onPointerDown={ripple}
      onPointerMove={attract}
      onPointerLeave={(event) => event.currentTarget.style.removeProperty("--attract")}
    >
      <span aria-hidden="true" />
      {children}
      {loading ? (
        <LoaderCircle size={20} className={styles.spinner} aria-hidden="true" />
      ) : (
        <ArrowRight size={20} aria-hidden="true" />
      )}
    </Button>
  );
}
