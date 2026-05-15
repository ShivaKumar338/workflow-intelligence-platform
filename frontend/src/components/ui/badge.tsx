import { cn } from "@/lib/utils";
import { cva, type VariantProps } from "class-variance-authority";

const badgeVariants = cva(
  "inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium transition-colors",
  {
    variants: {
      variant: {
        default:
          "border-indigo-500/30 bg-indigo-500/15 text-indigo-200 hover:bg-indigo-500/25",
        secondary:
          "border-white/10 bg-white/5 text-slate-300 hover:bg-white/10",
        outline: "border-white/15 text-slate-300",
        success:
          "border-emerald-500/30 bg-emerald-500/15 text-emerald-200",
        warning:
          "border-amber-500/30 bg-amber-500/15 text-amber-200",
        danger: "border-rose-500/30 bg-rose-500/15 text-rose-200",
      },
    },
    defaultVariants: { variant: "default" },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return (
    <div className={cn(badgeVariants({ variant }), className)} {...props} />
  );
}
