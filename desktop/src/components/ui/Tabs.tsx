interface TabsProps {
  items: { key: string; label: string }[];
  activeKey: string;
  onChange: (key: string) => void;
}

/** 下划线式标签页 */
export function Tabs({ items, activeKey, onChange }: TabsProps) {
  return (
    <div className="tabs" role="tablist">
      {items.map((item) => (
        <button
          key={item.key}
          role="tab"
          aria-selected={item.key === activeKey}
          className={`tabs__item${item.key === activeKey ? " tabs__item--active" : ""}`}
          onClick={() => onChange(item.key)}
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}
