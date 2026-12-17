import { Search } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { useDebounced } from "../../lib/useDebounced.ts";
import { fieldAria } from "./Field.tsx";
import { FIELD } from "./styles.ts";

/**
 * A search box that reports its text once typing settles (300 ms). It follows `value` when the
 * address changes from outside (Back button, "Clear filters") without undoing what is being typed.
 */
export function SearchField({
  id,
  label,
  value,
  onSearch,
}: {
  id: string;
  label: string;
  value: string;
  onSearch: (text: string) => void;
}) {
  const [typed, setTyped] = useState(value);
  const sent = useRef(value);
  const settled = useDebounced(typed);

  useEffect(() => {
    if (value !== sent.current) {
      sent.current = value;
      setTyped(value);
    }
  }, [value]);

  useEffect(() => {
    if (settled === typed && settled !== sent.current) {
      sent.current = settled;
      onSearch(settled);
    }
  }, [settled, typed, onSearch]);

  return (
    <div>
      <label htmlFor={id} className="text-xs text-ink-muted">
        {label}
      </label>
      <div className="relative">
        <Search
          aria-hidden="true"
          className="pointer-events-none absolute left-2.5 top-1/2 mt-0.5 size-4 -translate-y-1/2 text-ink-muted"
        />
        <input
          {...fieldAria(id)}
          type="search"
          value={typed}
          onChange={(event) => setTyped(event.target.value)}
          className={`${FIELD} pl-8`}
        />
      </div>
    </div>
  );
}
