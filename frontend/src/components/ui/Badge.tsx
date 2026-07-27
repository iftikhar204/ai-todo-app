import type { ReactNode } from "react";

interface BadgeProps {
  children: ReactNode;
  variant?: string;
  title?: string;
}

export function Badge({ children, variant, title }: BadgeProps) {
  const className = variant ? `badge badge--${variant}` : "badge";
  return (
    <span className={className} title={title}>
      {children}
    </span>
  );
}
