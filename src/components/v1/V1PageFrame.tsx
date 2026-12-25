import React from 'react';
import { cn } from '../../lib/utils';

export interface V1PageFrameProps {
  /**
   * Page title. Omit for chrome-only framing — used when a page already renders its own
   * complete v1 header internally, so the two never stack.
   */
  title?: string;
  /** One plain sentence under the title: what the page is for. */
  description?: string;
  /** Right-aligned header slot (buttons, tabs, filters). */
  actions?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
  contentClassName?: string;
}

/** The one page header and page padding. A page that draws its own header passes no title. */
export function V1PageFrame({
  title,
  description,
  actions,
  children,
  className,
  contentClassName,
}: V1PageFrameProps) {
  const showHeader = Boolean(title || description || actions);
  return (
    <div className={cn('v1-page', className)}>
      {showHeader && (
        <header className="v1-header">
          <div className="v1-header-left min-w-0">
            {title && <h1 className="v1-title-page m-0">{title}</h1>}
            {description && <p className="mt-1.5 text-[15px] text-slate-400 max-w-[70ch]">{description}</p>}
          </div>
          {actions ? <div className="v1-header-actions">{actions}</div> : null}
        </header>
      )}
      <div className={contentClassName}>{children}</div>
    </div>
  );
}

export default V1PageFrame;
