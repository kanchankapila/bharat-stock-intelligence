import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { Value, StatTile, ProvenanceTag, TierMeter, FreshnessChip } from './DataParts';
import { rankerFreshness, livePriceFreshness } from './freshness';

const html = (el: React.ReactElement) => renderToStaticMarkup(el);
// 2026-12-21 is a Monday. 04:30Z = 10:00 IST.
const MON_10_IST = new Date('2026-12-21T04:30:00Z');

describe('Value: missing data is a dash, never a number', () => {
  for (const v of [null, undefined, NaN]) {
    it(`renders ${String(v)} as a dash titled "No data"`, () => {
      const out = html(<Value value={v as number | null | undefined} />);
      expect(out).toContain('—');
      expect(out).toContain('title="No data"');
      expect(out).not.toMatch(/>0/);
    });
  }
  it('renders a real zero as a flat zero, not a dash', () => {
    expect(html(<Value value={0} />)).toMatch(/data-state="flat"[^>]*>0\.00%/);
  });
  it('signs a percentage with a true minus and colours it by direction', () => {
    expect(html(<Value value={-1.5} />)).toMatch(/v1-text-bearish[^>]*data-state="down"[^>]*>−1\.50%/);
    expect(html(<Value value={2} arrow />)).toMatch(/v1-text-bullish[^>]*data-state="up"[^>]*>▲ \+2\.00%/);
  });
  it('groups prices the Indian way and does not colour them', () => {
    expect(html(<Value value={123456.5} kind="price" />)).toMatch(/class="font-data tabular-nums whitespace-nowrap">1,23,456\.50/);
  });
  it('greys out a stale value', () => {
    expect(html(<Value value={5} stale />)).toContain('data-state="stale"');
  });
});

describe('StatTile: sample size is shown and under 20 is flagged', () => {
  it('flags n < 20 as LOW-DATA', () => {
    expect(html(<StatTile label="Hit rate" value={55} sample={14} />)).toContain('LOW-DATA');
  });
  it('does not flag n = 20', () => {
    expect(html(<StatTile label="Hit rate" value={55} sample={20} />)).not.toContain('LOW-DATA');
  });
});

describe('ProvenanceTag', () => {
  it('shows source and IST capture time', () => {
    const out = html(<ProvenanceTag source="unified_recommendations" capturedAt="2026-12-21T10:00:00Z" now={MON_10_IST} />);
    expect(out).toContain('unified_recommendations');
    expect(out).toContain('15:30 IST');
  });
  it('never invents a clock time for a date-only value', () => {
    const out = html(<ProvenanceTag source="unified_recommendations" capturedAt="2026-12-22" now={MON_10_IST} />);
    expect(out).toContain('unified_recommendations · 2026-12-22');
    expect(out).not.toContain('IST');
    expect(out).not.toContain('ago');
  });
  it('says when the producer gave no time, instead of inventing one', () => {
    expect(html(<ProvenanceTag source="live cache" capturedAt={null} />)).toContain('time not reported');
  });
});

describe('TierMeter and FreshnessChip', () => {
  it('labels a tier as a rank bucket, not a probability', () => {
    expect(html(<TierMeter tier="S_ELITE" />)).toContain('Rank bucket, not a probability');
  });
  it('renders the state it is given', () => {
    expect(html(<FreshnessChip state="stale" />)).toContain('bsi-healthchip bsi-healthchip-stale');
  });
});

describe('rankerFreshness counts missed weekday sessions, not minutes', () => {
  it('Friday ranking read on Monday morning is fresh', () => {
    expect(rankerFreshness('2026-12-18', MON_10_IST)).toEqual({ state: 'fresh', behind: 0 });
  });
  it('Thursday ranking on Monday has missed one session', () => {
    expect(rankerFreshness('2026-12-17', MON_10_IST)).toEqual({ state: 'stale', behind: 1 });
  });
  it('a ranking two or more sessions old is an error', () => {
    expect(rankerFreshness('2026-12-10', MON_10_IST).state).toBe('error');
  });
  it('accepts a timestamp and reads its date', () => {
    expect(rankerFreshness('2026-12-21T00:40:00+05:30', MON_10_IST).state).toBe('fresh');
  });
  it('no ranking is unknown, not fresh', () => {
    expect(rankerFreshness(null, MON_10_IST)).toEqual({ state: 'unknown', behind: null });
  });
});

describe('livePriceFreshness follows the session', () => {
  const ago = (min: number) => new Date(MON_10_IST.getTime() - min * 60_000).toISOString();
  it('fresh within 5 minutes in session', () => {
    expect(livePriceFreshness(ago(2), true, MON_10_IST)).toBe('fresh');
  });
  it('stale after 5 minutes in session', () => {
    expect(livePriceFreshness(ago(15), true, MON_10_IST)).toBe('stale');
  });
  it('error after 30 minutes in session', () => {
    expect(livePriceFreshness(ago(60), true, MON_10_IST)).toBe('error');
  });
  it('an old last print is fine when the market is closed', () => {
    expect(livePriceFreshness(ago(18 * 60), false, MON_10_IST)).toBe('fresh');
  });
  it('no capture time is unknown', () => {
    expect(livePriceFreshness(null, true, MON_10_IST)).toBe('unknown');
  });
});
