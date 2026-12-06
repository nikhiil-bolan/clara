import type { HTMLAttributes, ReactNode } from "react";

type SurfaceProps = HTMLAttributes<HTMLElement> & {
  children: ReactNode;
  title?: string;
  description?: string;
  action?: ReactNode;
};

export function Surface({ children, title, description, action, className = "", ...props }: SurfaceProps) {
  return (
    <section className={`cl-surface ${className}`.trim()} {...props}>
      {(title || description || action) && (
        <header className="cl-surface__header">
          <div>
            {title && <h2 className="cl-surface__title">{title}</h2>}
            {description && <p className="cl-surface__description">{description}</p>}
          </div>
          {action}
        </header>
      )}
      <div className="cl-surface__body">{children}</div>
    </section>
  );
}
