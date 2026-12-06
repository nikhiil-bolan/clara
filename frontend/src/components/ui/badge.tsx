import type { HTMLAttributes } from "react";

type BadgeTone = "neutral" | "dark" | "outline";
export function Badge({ tone = "neutral", className = "", children, ...props }: HTMLAttributes<HTMLSpanElement> & { tone?: BadgeTone }) {
  return <span className={`cl-badge cl-badge--${tone} ${className}`.trim()} {...props}>{children}</span>;
}
