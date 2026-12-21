import fs from 'node:fs';
import path from 'node:path';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import glossary from '../shared/glossary.json';
import { Card } from './Card';
import { findTerm, TermText } from './TermText';

const id = (s: string) => findTerm(s)?.term.id ?? null;

describe('TermText', () => {
  it('picks the specific term and ignores ordinary words', () => {
    expect(['IV Rank', 'Put IV', 'OI Chg%', 'Total Call OI', 'Put-Call Ratio (PCR)', 'INDIA VIX', 'R:R', 'RSI (14)', '200 DMA HEALTH'].map(id))
      .toEqual(['iv_rank', 'iv', 'oi_change', 'oi', 'pcr', 'vix', 'risk_reward', 'rsi', 'breadth']);
    expect(['Symbol', 'Price', 'Live Hit Rates', 'Topic', 'Coins', 'Private'].map(id)).toEqual([null, null, null, null, null, null]);
  });

  it('keeps the label text exactly as it was', () => {
    const text = (s: string) => renderToStaticMarkup(<TermText>{s}</TermText>).replace(/<[^>]+>/g, '');
    expect(text('Avg RSI (14) now')).toBe('Avg RSI (14) now');
    expect(renderToStaticMarkup(<TermText>Symbol</TermText>)).toBe('Symbol');
  });

  it('is reachable by keyboard, and shared cards use it', () => {
    expect(renderToStaticMarkup(<TermText>PCR</TermText>)).toContain('tabindex="0"');
    expect(renderToStaticMarkup(<Card title="MACD Analysis">x</Card>)).toContain('cursor-help');
  });

  it('every term has a status the page can label', () => {
    for (const t of glossary.terms) expect(glossary.status_labels, t.id).toHaveProperty(t.status);
  });

  it('every page file wired to the glossary imports it', () => {
    const dir = path.resolve('src/components');
    const files = fs.readdirSync(dir, { recursive: true }).map(String).filter(f => f.endsWith('.tsx') && !f.includes('.test.') && !f.endsWith('TermText.tsx'));
    const using = files.filter(f => fs.readFileSync(path.join(dir, f), 'utf8').includes('<TermText>'));
    expect(using.length).toBeGreaterThan(20);
    for (const f of using) expect(fs.readFileSync(path.join(dir, f), 'utf8'), f).toMatch(/import \{ TermText \} from '\.\.?\/TermText'/);
  });
});
