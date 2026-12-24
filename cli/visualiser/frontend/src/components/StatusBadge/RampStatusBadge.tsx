import { statusChipVariant } from "../../api/status-variant";
import type { DocTypeKey } from "../../api/types";
import { useStatusRamp } from "../../api/use-status-ramp";
import { StatusBadge } from "./StatusBadge";

export interface RampStatusBadgeProps {
  type: DocTypeKey;
  status: string | null;
  className: string;
}

export function RampStatusBadge({
  type,
  status,
  className,
}: RampStatusBadgeProps) {
  const reading = useStatusRamp(type);
  if (reading.status !== "declared" || status === null) return null;
  return (
    <div className={className}>
      <StatusBadge
        value={status}
        variant={statusChipVariant(reading, status)}
      />
    </div>
  );
}
