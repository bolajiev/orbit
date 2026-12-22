import {
  Ban,
  BadgeCheck,
  BrainCircuit,
  CheckCheck,
  CheckCircle2,
  CircleX,
  FilePlus2,
  LifeBuoy,
  ListTree,
  Play,
  RefreshCw,
  RotateCw,
  ShieldAlert,
  ShieldCheck,
  Wrench,
  XCircle,
} from "lucide-react";
import { cn, eventTone } from "@/lib/format";

const ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  "task.created": FilePlus2,
  "task.planning.started": BrainCircuit,
  "task.plan.created": ListTree,
  "task.step.started": Play,
  "task.tool.called": Wrench,
  "task.tool.completed": CheckCheck,
  "task.tool.failed": XCircle,
  "task.approval.required": ShieldAlert,
  "task.approval.resolved": ShieldCheck,
  "task.step.completed": CheckCircle2,
  "task.step.failed": CircleX,
  "task.step.cancelled": Ban,
  "task.retry.started": RotateCw,
  "task.completed": BadgeCheck,
  "task.failed": XCircle,
  "task.cancelled": Ban,
  "task.recovery.detected": LifeBuoy,
  "task.recovery.resumed": RefreshCw,
};

export function EventIcon({
  type,
  className,
  iconClassName,
}: {
  type: string;
  className?: string;
  iconClassName?: string;
}) {
  const Icon = ICONS[type] || FilePlus2;
  return (
    <span
      className={cn(
        "inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full border",
        eventTone(type),
        className,
      )}
    >
      <Icon className={cn("h-3.5 w-3.5", iconClassName)} />
    </span>
  );
}
