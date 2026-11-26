import { AlertOctagon } from "lucide-react";
import { cn, FLAG_LABEL, FLAG_STYLES } from "@/lib/utils";
import type { Flag } from "@/lib/types";

export function FlagBadge({ flag, critical = false }: { flag: Flag; critical?: boolean }) {
  return (
    <span
      data-flag={flag}
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset",
        FLAG_STYLES[flag],
      )}
    >
      {critical && <AlertOctagon className="h-3.5 w-3.5" aria-hidden="true" />}
      {FLAG_LABEL[flag]}
      {critical && <span className="sr-only"> (far outside the range)</span>}
    </span>
  );
}
