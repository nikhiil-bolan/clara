import type { ReactNode } from "react";
import "./layout.css";
export function SectionHeading({ eyebrow, title, description, action }: { eyebrow: string; title: string; description?: string; action?: ReactNode }) {
  return <div className="cl-section-heading"><div><p className="cl-eyebrow">{eyebrow}</p><h2>{title}</h2>{description && <p className="cl-section-heading__description">{description}</p>}</div>{action && <div className="cl-section-heading__action">{action}</div>}</div>;
}
