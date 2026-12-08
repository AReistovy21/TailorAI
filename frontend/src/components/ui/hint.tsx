// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import * as React from "react"
import { Tooltip } from "@/components/ui/tooltip"

/** The tooltip composition for icon and pill controls ("Dictate", or "Dictate (⌘D)" with a shortcut). */
export function Hint({ label, shortcut, side = "top", children }: {
  label: string
  shortcut?: string
  side?: "top" | "bottom" | "left" | "right"
  children: React.ReactNode
}) {
  return <Tooltip label={shortcut ? `${label} (${shortcut})` : label} side={side}>{children}</Tooltip>
}
