import "./StatusBadge.css";

export type ExpenseStatus =
  | "DRAFT"
  | "SUBMITTED"
  | "RETURNED"
  | "APPROVED"
  | "REJECTED";

interface StatusBadgeProps {
  status: ExpenseStatus;
}

const STATUS_LABEL: Record<ExpenseStatus, string> = {
  DRAFT: "Draft",
  SUBMITTED: "Submitted",
  RETURNED: "Returned",
  APPROVED: "Approved",
  REJECTED: "Rejected",
};

export function StatusBadge({ status }: StatusBadgeProps) {
  return (
    <span className={["status-badge", `status-badge--${status.toLowerCase()}`].join(" ")}>
      {STATUS_LABEL[status]}
    </span>
  );
}
