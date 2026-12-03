import type { ReactNode } from 'react';
import { cn } from '@/lib/cn';

export interface TabOption<T extends string = string> {
  id: T;
  label: string;
  count?: number;
  icon?: ReactNode;
}

interface TabsProps<T extends string = string> {
  tabs: TabOption<T>[];
  activeTab: T;
  onChange: (id: T) => void;
  variant?: 'underline' | 'pill';
  className?: string;
}

export function Tabs<T extends string = string>({
  tabs,
  activeTab,
  onChange,
  variant = 'underline',
  className,
}: TabsProps<T>) {
  if (variant === 'pill') {
    return (
      <div
        role="tablist"
        className={cn('inline-flex flex-wrap items-center gap-1 rounded-lg border border-[#D9E1DC] bg-[#F4F7F4] p-1', className)}
      >
        {tabs.map((tab) => {
          const active = tab.id === activeTab;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => onChange(tab.id)}
              className={cn(
                'inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer',
                'focus:outline-none focus-visible:ring-2 focus-visible:ring-[#142B29]',
                active
                  ? 'bg-white text-[#142B29] shadow-xs border border-[#D9E1DC]'
                  : 'text-[#64736F] hover:text-[#132321] border border-transparent'
              )}
            >
              {tab.icon}
              <span>{tab.label}</span>
              {typeof tab.count === 'number' ? (
                <span
                  className={cn(
                    'rounded-full px-1.5 py-0.5 text-[11px] font-semibold tabular-nums',
                    active ? 'bg-[#C2D94E] text-[#132321]' : 'bg-[#E2E8E4] text-[#64736F]'
                  )}
                >
                  {tab.count}
                </span>
              ) : null}
            </button>
          );
        })}
      </div>
    );
  }

  return (
    <div
      role="tablist"
      className={cn('flex flex-wrap items-center gap-1 border-b border-[#D9E1DC]', className)}
    >
      {tabs.map((tab) => {
        const active = tab.id === activeTab;
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(tab.id)}
            className={cn(
              'relative inline-flex items-center gap-2 px-3.5 py-2.5 text-sm font-medium transition-colors cursor-pointer',
              'focus:outline-none focus-visible:ring-2 focus-visible:ring-[#142B29]',
              active
                ? 'text-[#142B29] font-semibold after:absolute after:inset-x-0 after:bottom-0 after:h-[3px] after:bg-[#C2D94E]'
                : 'text-[#64736F] hover:text-[#132321]'
            )}
          >
            {tab.icon}
            <span>{tab.label}</span>
            {typeof tab.count === 'number' ? (
              <span
                className={cn(
                  'rounded-full px-1.5 py-0.5 text-[11px] font-semibold tabular-nums',
                  active ? 'bg-[#C2D94E] text-[#132321]' : 'bg-[#EEF2F4] text-[#64736F]'
                )}
              >
                {tab.count}
              </span>
            ) : null}
          </button>
        );
      })}
    </div>
  );
}
