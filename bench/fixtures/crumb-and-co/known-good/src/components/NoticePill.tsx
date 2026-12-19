// components.json NoticePill: the shadcn badge, notice variant. Static, not interactive.
import type { ReactNode } from "react";

import { Badge } from "@/components/ui/badge";

export interface NoticePillProps {
  children: ReactNode;
  className?: string;
}

export function NoticePill({ children, className }: NoticePillProps) {
  return (
    <Badge asChild variant="notice" size="default" className={className}>
      <p data-region="cake-notice">{children}</p>
    </Badge>
  );
}
