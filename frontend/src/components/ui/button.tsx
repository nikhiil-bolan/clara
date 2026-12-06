import type { ButtonHTMLAttributes, ReactNode } from "react";

type ButtonVariant = "primary" | "secondary" | "quiet" | "danger";
type ButtonSize = "sm" | "md" | "lg";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
  leading?: ReactNode;
  trailing?: ReactNode;
};

export function Button({
  variant = "primary",
  size = "md",
  leading,
  trailing,
  className = "",
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      className={`cl-button cl-button--${variant} cl-button--${size} ${className}`.trim()}
      {...props}
    >
      {leading && <span className="cl-button__icon">{leading}</span>}
      <span>{children}</span>
      {trailing && <span className="cl-button__icon">{trailing}</span>}
    </button>
  );
}
