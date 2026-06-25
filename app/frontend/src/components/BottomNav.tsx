import { LucideIcon } from 'lucide-react';

export interface BottomNavItem {
  label: string;
  icon: LucideIcon;
  onClick: () => void;
  active?: boolean;
}

interface BottomNavProps {
  items: BottomNavItem[];
}

/** Mobile-first bottom navigation. Hidden on md+ screens. */
export default function BottomNav({ items }: BottomNavProps) {
  return (
    <nav className="md:hidden fixed bottom-0 inset-x-0 z-20 bg-white border-t shadow-[0_-1px_3px_rgba(0,0,0,0.06)]">
      <div className="flex items-stretch justify-around">
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <button
              key={item.label}
              onClick={item.onClick}
              className={`flex-1 flex flex-col items-center justify-center gap-0.5 py-2 min-h-[56px] text-[11px] ${
                item.active ? 'text-primary font-semibold' : 'text-gray-500'
              }`}
            >
              <Icon className="w-5 h-5" />
              {item.label}
            </button>
          );
        })}
      </div>
    </nav>
  );
}
