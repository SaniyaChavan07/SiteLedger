import type { HTMLAttributes, ReactNode } from "react";
import "./Card.css";

interface CardProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode;
  padding?: "none" | "sm" | "md" | "lg";
}

export function Card({ children, padding = "md", className = "", ...rest }: CardProps) {
  return (
    <div className={["card", `card--p-${padding}`, className].filter(Boolean).join(" ")} {...rest}>
      {children}
    </div>
  );
}
