import type { InputHTMLAttributes, TextareaHTMLAttributes } from "react";
import "./ui.css";

interface FieldProps { label: string; hint?: string; error?: string; id: string; }
export function Input({ label, hint, error, id, className = "", ...props }: FieldProps & InputHTMLAttributes<HTMLInputElement>) {
  return <div className="cl-field"><label className="cl-field__label" htmlFor={id}>{label}</label><input id={id} className={`cl-input ${error ? "cl-input--error" : ""} ${className}`} aria-invalid={!!error} aria-describedby={error ? `${id}-error` : hint ? `${id}-hint` : undefined} {...props}/>{error ? <p className="cl-field__error" id={`${id}-error`}>{error}</p> : hint ? <p className="cl-field__hint" id={`${id}-hint`}>{hint}</p> : null}</div>;
}
export function Textarea({ label, hint, error, id, className = "", ...props }: FieldProps & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <div className="cl-field"><label className="cl-field__label" htmlFor={id}>{label}</label><textarea id={id} className={`cl-textarea ${error ? "cl-input--error" : ""} ${className}`} aria-invalid={!!error} aria-describedby={error ? `${id}-error` : hint ? `${id}-hint` : undefined} {...props}/>{error ? <p className="cl-field__error" id={`${id}-error`}>{error}</p> : hint ? <p className="cl-field__hint" id={`${id}-hint`}>{hint}</p> : null}</div>;
}
