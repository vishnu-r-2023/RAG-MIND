"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

interface SwitchProps extends Omit<React.ButtonHTMLAttributes<HTMLButtonElement>, "onChange"> {
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
}

export function Switch({ checked, onCheckedChange, className, ...props }: SwitchProps) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      className={cn(
        "focus-ring inline-flex h-6 w-11 items-center rounded-full border transition-colors",
        checked ? "border-primary bg-primary" : "border-input bg-muted",
        className
      )}
      onClick={() => onCheckedChange(!checked)}
      {...props}
    >
      <span className={cn("h-5 w-5 rounded-full bg-background shadow-sm transition-transform", checked ? "translate-x-5" : "translate-x-0.5")} />
    </button>
  );
}
