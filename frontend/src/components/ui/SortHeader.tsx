import { ArrowDown, ArrowUp } from "lucide-react";

/**
 * A column header that asks the API to sort. `sort` is the API's value ("name" or "-name"):
 * the first click sorts ascending, the next one descending.
 */
export function SortHeader({
  field,
  label,
  sort,
  onSort,
  align = "left",
}: {
  field: string;
  label: string;
  sort: string;
  onSort: (value: string) => void;
  align?: "left" | "right";
}) {
  const active = sort === field || sort === `-${field}`;
  const descending = sort === `-${field}`;
  return (
    <th
      scope="col"
      aria-sort={active ? (descending ? "descending" : "ascending") : "none"}
      className={`px-3 py-2 font-medium ${align === "right" ? "text-right" : "text-left"}`}
    >
      <button
        type="button"
        onClick={() => onSort(active && !descending ? `-${field}` : field)}
        className={`inline-flex items-center gap-1 hover:text-ink ${active ? "text-ink" : ""}`}
      >
        {label}
        {active &&
          (descending ? (
            <ArrowDown aria-hidden="true" className="size-3" />
          ) : (
            <ArrowUp aria-hidden="true" className="size-3" />
          ))}
      </button>
    </th>
  );
}
