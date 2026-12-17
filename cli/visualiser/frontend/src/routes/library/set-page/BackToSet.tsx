import styles from "./BackToSet.module.css";
import { SetUrlLink } from "./SetUrlLink";
import { useSetUrl } from "./set-url";

export function BackToSet() {
  const { label } = useSetUrl();
  return (
    <div className={styles.backToSet}>
      <SetUrlLink className={styles.link}>‹ Back to {label}</SetUrlLink>
    </div>
  );
}
