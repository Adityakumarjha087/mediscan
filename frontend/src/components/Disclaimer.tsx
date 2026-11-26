import { ShieldAlert } from "lucide-react";
import { cn } from "@/lib/utils";

export const DISCLAIMER_TEXT =
  "MediScan is an educational tool and does NOT provide medical advice, diagnosis or treatment. Reference ranges vary between laboratories. Always discuss your results with a qualified healthcare professional.";

export function DisclaimerBanner({ text = DISCLAIMER_TEXT, className }: { text?: string; className?: string }) {
  return (
    <aside
      role="note"
      aria-label="Medical disclaimer"
      data-testid="disclaimer"
      className={cn(
        "flex items-start gap-2 border-b border-amber-300 bg-amber-50 px-4 py-2 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-100",
        className,
      )}
    >
      <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <p>
        <strong>Not medical advice.</strong> {text.replace(/^MediScan is/, "This is")}
      </p>
    </aside>
  );
}
