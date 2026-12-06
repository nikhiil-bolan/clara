import type { InputHTMLAttributes } from "react";

type TextFieldProps = InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  hint?: string;
  error?: string;
};

export function TextField({ label, hint, error, id, className = "", ...props }: TextFieldProps) {
  const fieldId = id ?? props.name;
  const hintId = hint || error ? `${fieldId}-message` : undefined;
  return (
    <div className="cl-field">
      <label className="cl-field__label" htmlFor={fieldId}>{label}</label>
      <input
        id={fieldId}
        className={`cl-input ${error ? "cl-input--error" : ""} ${className}`.trim()}
        aria-invalid={Boolean(error)}
        aria-describedby={hintId}
        {...props}
      />
      {hint && !error && <p className="cl-field__hint" id={hintId}>{hint}</p>}
      {error && <p className="cl-field__error" id={hintId}>{error}</p>}
    </div>
  );
}
