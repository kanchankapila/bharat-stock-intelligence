import React from 'react';
import { cn } from '../lib/utils';
import { TermText } from './TermText';

export type CardVariant = 'default' | 'elevated' | 'accent' | 'ghost';

export interface CardProps {
  children: React.ReactNode;
  className?: string;
  title?: string;
  icon?: any;
  onClick?: () => void;
  action?: React.ReactNode;
  variant?: CardVariant;
  dense?: boolean;
}

const variantBase: Record<CardVariant, string> = {
  default:  'bg-white',
  elevated: 'glass-strong',
  accent:   'bg-indigo-950',
  ghost:    'bg-transparent',
};

export const Card = React.forwardRef<HTMLDivElement, CardProps>(({
  children,
  className,
  title,
  icon: Icon,
  onClick,
  action,
  variant = 'default',
  dense = false,
}, ref) => (
  <div
    ref={ref}
    className={cn(
      'rounded-[10px] overflow-hidden border border-transparent transition-shadow duration-200',
      variantBase[variant],
      onClick && 'cursor-pointer hover:border-slate-700',
      className
    )}
    onClick={onClick}
  >
    {title && (
      <div className={cn(dense ? 'px-4 pt-3.5' : 'px-5 pt-5', 'flex items-center justify-between gap-3')}>
        <h3 className="v1-title-card flex items-center gap-2 min-w-0 sentence">
          {Icon && <Icon className="w-4 h-4 text-slate-500 shrink-0" aria-hidden="true" />}
          <TermText>{title}</TermText>
        </h3>
        {action ?? null}
      </div>
    )}
    <div className={dense ? 'p-4' : 'p-5'}>{children}</div>
  </div>
));

Card.displayName = 'Card';
