import styles from "./DocumentLoadingState.module.css";

export function DocumentLoadingState() {
  return (
    <p className={styles.loading} role="status">
      Loading…
    </p>
  );
}
