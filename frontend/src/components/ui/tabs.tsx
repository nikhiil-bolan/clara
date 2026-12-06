 "use client";

export type TabItem = { id: string; label: string; count?: string };
export function Tabs({ items, value, onChange, ariaLabel = "Sections" }: {
  items: TabItem[];
  value: string;
  onChange: (value: string) => void;
  ariaLabel?: string;
}) {
  return (
    <div className="cl-tabs" role="tablist" aria-label={ariaLabel}>
      {items.map((item) => (
        <button
          key={item.id}
          type="button"
          role="tab"
          aria-selected={value === item.id}
          className={`cl-tab ${value === item.id ? "is-active" : ""}`}
          onClick={() => onChange(item.id)}
        >
          {item.label}
          {item.count && <span className="cl-tab__count">{item.count}</span>}
        </button>
      ))}
    </div>
  );
}
