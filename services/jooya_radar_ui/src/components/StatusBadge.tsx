import type { ReactNode } from "react";

interface StatusBadgeProps {
  color: string;
  children: ReactNode;
}

export function StatusBadge({ color, children }: StatusBadgeProps) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-1 text-xs font-semibold uppercase ${color} bg-opacity-15`}
    >
      {children}
    </span>
  );
}
