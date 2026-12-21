import React, { useId, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import glossary from '../shared/glossary.json';

type Term = (typeof glossary.terms)[number];

const PATTERNS = glossary.terms.map(term => ({ term, re: new RegExp(`(?<!\\w)(?:${term.match})(?!\\w)`, 'i') }));
const STATUS: Record<string, string> = glossary.status_labels;
const TONE: Record<string, string> = {
  no_edge: 'text-rose-300', costs: 'text-amber-300', lead: 'text-amber-300', untested: 'text-slate-300', context: 'text-sky-300', practice: 'text-sky-300',
};
const WIDTH = 300;

export function findTerm(text: string): { term: Term; start: number; end: number } | null {
  for (const { term, re } of PATTERNS) {
    const m = re.exec(text);
    if (m) return { term, start: m.index, end: m.index + m[0].length };
  }
  return null;
}

/** A label whose trading term (if any) explains itself on hover, focus or tap. Text without a known term renders unchanged. */
export function TermText({ children }: { children: string }) {
  const id = useId();
  const ref = useRef<HTMLSpanElement>(null);
  const [at, setAt] = useState<React.CSSProperties | null>(null);
  const hit = findTerm(children);
  if (!hit) return <>{children}</>;

  const show = () => {
    const r = ref.current?.getBoundingClientRect();
    if (!r) return;
    const left = Math.max(8, Math.min(r.left, window.innerWidth - WIDTH - 8));
    // Rendered in a portal because cards and table wrappers clip their overflow.
    setAt(r.bottom > window.innerHeight * 0.65 ? { left, bottom: window.innerHeight - r.top + 6 } : { left, top: r.bottom + 6 });
  };
  const hide = () => setAt(null);
  const { term } = hit;

  return (
    <>
      {children.slice(0, hit.start)}
      <span
        ref={ref}
        tabIndex={0}
        aria-describedby={at ? id : undefined}
        className="cursor-help underline decoration-dotted decoration-slate-500 underline-offset-2 rounded-sm focus-visible:outline focus-visible:outline-1 focus-visible:outline-indigo-400"
        onMouseEnter={show}
        onMouseLeave={hide}
        onFocus={show}
        onBlur={hide}
        onKeyDown={e => { if (e.key === 'Escape') hide(); }}
      >
        {children.slice(hit.start, hit.end)}
      </span>
      {children.slice(hit.end)}
      {at && createPortal(
        <div
          id={id}
          role="tooltip"
          style={{ position: 'fixed', width: WIDTH, zIndex: 9999, ...at }}
          className="pointer-events-none rounded-lg border border-white/15 bg-[#0d0f15] p-3 text-left text-xs leading-relaxed text-slate-300 shadow-xl"
        >
          <div className="mb-1 font-semibold text-slate-100">{term.label}</div>
          <p>{term.meaning}</p>
          <p className="mt-1.5 text-slate-400">{term.role}</p>
          <p className="mt-1.5"><span className={`font-semibold ${TONE[term.status] ?? ''}`}>{STATUS[term.status]}.</span> {term.evidence}</p>
        </div>,
        document.body,
      )}
    </>
  );
}
