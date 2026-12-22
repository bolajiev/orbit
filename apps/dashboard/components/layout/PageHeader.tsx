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
    <div className="mb-7 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <h1 className="font-display text-[2.5rem] font-normal leading-[0.98] tracking-[-0.01em] text-bone-50 sm:text-[2.85rem]">
          {title}
        </h1>
        {description ? (
          <p className="mt-2.5 max-w-2xl text-[13.5px] leading-relaxed text-bone-400">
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
    <div className="flex items-start justify-between gap-3 rounded-[10px] border border-rose-400/25 bg-rose-500/[0.07] px-3.5 py-2.5 text-xs leading-relaxed text-rose-200">
      <span className="break-words">{message}</span>
      {onDismiss ? (
        <button
          type="button"
          onClick={onDismiss}
          className="shrink-0 text-rose-300/70 transition hover:text-rose-100"
        >
          Dismiss
        </button>
      ) : null}
    </div>
  );
}
