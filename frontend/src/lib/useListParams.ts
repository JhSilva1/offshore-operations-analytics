import { useSearchParams } from "react-router";

/**
 * List state kept in the address (?page=2&sort=-build_year&status=standby), so a filtered list
 * can be bookmarked and the Back button works. Changing a filter or the sort goes back to page 1.
 */
export function useListParams<F extends string>(filterNames: readonly F[], defaultSort: string) {
  const [params, setParams] = useSearchParams();
  const filters = Object.fromEntries(
    filterNames.map((name) => [name, params.get(name) ?? ""]),
  ) as Record<F, string>;
  const page = Math.max(1, Number(params.get("page")) || 1);
  const sort = params.get("sort") || defaultSort;

  function change(updates: Record<string, string>, keepPage = false) {
    setParams(
      (current) => {
        const next = new URLSearchParams(current);
        for (const [key, value] of Object.entries(updates)) {
          if (value) next.set(key, value);
          else next.delete(key);
        }
        if (!keepPage) next.delete("page");
        return next;
      },
      { replace: true },
    );
  }

  return {
    filters,
    page,
    sort,
    setFilter: (name: F, value: string) => change({ [name]: value }),
    setSort: (value: string) => change({ sort: value }),
    setPage: (value: number) => change({ page: value > 1 ? String(value) : "" }, true),
    clear: () => setParams(new URLSearchParams(), { replace: true }),
    isFiltered: filterNames.some((name) => params.get(name)),
  };
}

/** Query string for the API: empty values are left out. */
export function toQuery(values: Record<string, string | number | null | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) {
    if (value !== null && value !== undefined && value !== "") search.set(key, String(value));
  }
  return search.toString();
}
