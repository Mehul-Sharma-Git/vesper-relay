// components.json Intro: the h1 tagline and the lead line.
import { cn } from "@/lib/utils";

export interface IntroProps {
  title: string;
  lead: string;
  className?: string;
}

export function Intro({ title, lead, className }: IntroProps) {
  return (
    <div data-region="intro" className={className}>
      <h1
        className={cn(
          "mt-sm max-w-[16ch] text-display-sm min-[37.5rem]:text-display-md min-[56.25rem]:text-display-lg",
        )}
      >
        {title}
      </h1>
      <p className="mt-sm max-w-measure text-lead text-muted-foreground">{lead}</p>
    </div>
  );
}
