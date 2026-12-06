import type { TextareaHTMLAttributes } from "react";

type TextAreaProps = TextareaHTMLAttributes<HTMLTextAreaElement> & {
  label: string;
  hint?: string;
  error?: string;
};

export function TextArea({ label, hint, error, id, className = "", ...props }: TextAreaProps) {
  const fieldId = id ?? props.name;
  const hintId = hint || error ? `${fieldId}-message` : undefined;
  return (
    <div className="cl-field">
      <label className="cl-field__label" htmlFor={fieldId}>{label}</label>
      <textarea
        id={fieldId}
        className={`cl-textarea ${error ? "cl-input--error" : ""} ${className}`.trim()}
        aria-invalid={Boolean(error)}
        aria-describedby={hintId}
        {...props}
      />
      {hint && !error && <p className="cl-field__hint" id={hintId}>{hint}</p>}
      {error && <p className="cl-field__error" id={hintId}>{error}</p>}
    </div>
  );
}
