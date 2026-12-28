export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="mb-7 flex flex-col gap-4 border-b border-white/[0.09] pb-6 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <div className="mb-2 flex items-center gap-2">
          <span className="h-2.5 w-2.5 bg-signal-500" aria-hidden="true" />
          <span className="font-mono text-[10px] uppercase tracking-[0.12em] text-bone-500">
            Orbit / {title.toLowerCase()}
          </span>
        </div>
        <h1 className="type-wide text-[2.35rem] uppercase text-bone-50 sm:text-[2.85rem]">
          {title}
        </h1>
        {description ? (
          <p className="mt-3 max-w-2xl text-[13.5px] leading-relaxed text-bone-400">
            {description}
          </p>
        ) : null}
      </div>
      {actions ? <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  );
}

export function ErrorBanner({
  message,
  onDismiss,
}: {
  message: string;
  onDismiss?: () => void;
}) {
  if (!message) return null;
  return (
    <div className="flex items-start justify-between gap-3 rounded-[3px] border border-rose-400/35 bg-rose-500/[0.08] px-3.5 py-2.5 text-xs leading-relaxed text-rose-200">
      <span className="break-words">{message}</span>
      {onDismiss ? (
        <button
          type="button"
          onClick={onDismiss}
          className="shrink-0 font-mono text-[10px] uppercase text-rose-300/80 transition hover:text-rose-100"
        >
          Dismiss
        </button>
      ) : null}
    </div>
  );
}
