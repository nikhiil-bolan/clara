import type { HTMLAttributes } from "react";
import "./ui.css";
export function Card({ className = "", ...props }: HTMLAttributes<HTMLElement>) { return <section className={`cl-card ${className}`.trim()} {...props}/>; }
export function CardHeader({ className = "", ...props }: HTMLAttributes<HTMLDivElement>) { return <div className={`cl-card__header ${className}`.trim()} {...props}/>; }
export function CardBody({ className = "", ...props }: HTMLAttributes<HTMLDivElement>) { return <div className={`cl-card__body ${className}`.trim()} {...props}/>; }
