// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import * as React from "react"

import { cn } from "@/lib/utils"

type Side = "top" | "bottom" | "left" | "right"

const SIDE: Record<Side, string> = {
  top: "bottom-full left-1/2 mb-1.5 -translate-x-1/2",
  bottom: "top-full left-1/2 mt-1.5 -translate-x-1/2",
  left: "right-full top-1/2 mr-1.5 -translate-y-1/2",
  right: "left-full top-1/2 ml-1.5 -translate-y-1/2",
}

/**
 * The passive tooltip bubble of the reference skin (bg-accent, 11px,
 * foreground/85). Deviation: CSS-only (hover or keyboard focus, 500ms rest),
 * not the Radix-based instance with transit areas and interaction layers.
 */
function Tooltip({ label, side = "top", children, className }: {
  label: string
  side?: Side
  children: React.ReactNode
  className?: string
}) {
  return (
    <span data-slot="tooltip" className={cn("group/tip relative inline-flex", className)}>
      {children}
      <span
        role="tooltip"
        data-slot="tooltip-content"
        className={cn(
          "pointer-events-none absolute z-50 w-max max-w-64 rounded-md bg-accent px-2 py-1 text-[11px] text-foreground/85 opacity-0 transition-opacity delay-0 group-hover/tip:opacity-100 group-hover/tip:delay-500 group-focus-within/tip:opacity-100",
          SIDE[side]
        )}
      >
        {label}
      </span>
    </span>
  )
}

export { Tooltip }
