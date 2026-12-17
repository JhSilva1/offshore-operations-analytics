// Shared class lists, so buttons, links and fields look the same on every page.

export const BUTTON_PRIMARY =
  "inline-flex items-center justify-center gap-2 rounded-md bg-accent px-3 py-1.5 text-sm font-semibold text-navy-950 transition-opacity hover:opacity-90 disabled:cursor-wait disabled:opacity-60";

export const BUTTON_SECONDARY =
  "inline-flex items-center justify-center gap-2 rounded-md border border-ocean-800 px-3 py-1.5 text-sm text-ink-muted transition-colors hover:border-accent hover:text-accent disabled:opacity-60";

export const FIELD =
  "mt-1 block w-full rounded-md border border-ocean-800 bg-navy-950 px-3 py-1.5 text-sm text-ink placeholder:text-ink-muted/60 focus:border-accent aria-[invalid=true]:border-critical";

export const LINK = "text-accent underline-offset-2 hover:underline";
