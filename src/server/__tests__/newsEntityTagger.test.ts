import { describe, it, expect } from 'vitest';
import { companyAliases, buildAliasIndex, extractSymbolsByName, NEWS_ALIAS_OVERRIDES } from '../newsEntityTagger';

describe('companyAliases', () => {
  it('strips legal suffixes', () => {
    expect(companyAliases('Infosys Limited')).toEqual(['Infosys']);
    expect(companyAliases('Bajaj Auto Ltd')).toEqual(['Bajaj Auto']);
  });
  it('drops parentheticals like (India)', () => {
    expect(companyAliases('Alphageo (India) Limited')).toEqual(['Alphageo']);
  });
  it('keeps meaningful multi-word names', () => {
    expect(companyAliases('Reliance Industries Limited')).toEqual(['Reliance Industries']);
    expect(companyAliases('HDFC Bank Limited')).toEqual(['HDFC Bank']);
  });
  it('skips a single generic word that would mass-false-match', () => {
    expect(companyAliases('Power Limited')).toEqual([]);
    expect(companyAliases('India Limited')).toEqual([]);
  });
});

describe('extractSymbolsByName', () => {
  const stocks = [
    { symbol: 'INFY',       name: 'Infosys Limited' },
    { symbol: 'HDFCBANK',   name: 'HDFC Bank Limited' },
    { symbol: 'BAJAJ-AUTO', name: 'Bajaj Auto Limited' },
    { symbol: 'RELIANCE',   name: 'Reliance Industries Limited' },
  ];
  const idx = buildAliasIndex(stocks, { TCS: ['TCS'] });

  it('tags by company NAME, not the ticker (the core fix)', () => {
    // Old ticker-match would miss all of these — prose never writes "INFY"/"HDFCBANK"/"BAJAJ-AUTO".
    expect(extractSymbolsByName('Infosys posted a strong Q1; margins improved', idx)).toEqual(['INFY']);
    expect(extractSymbolsByName('HDFC Bank raised deposit rates today', idx)).toEqual(['HDFCBANK']);
    expect(extractSymbolsByName('Bajaj Auto monthly sales rose 12%', idx)).toEqual(['BAJAJ-AUTO']);
  });

  it('honors word boundaries (no substring false hits)', () => {
    // "Reliance" must not fire on "self-reliance" mid-word, and Infosys must be whole-word
    expect(extractSymbolsByName('a story about self-reliance and grit', idx)).toEqual([]);
  });

  it('picks up curated short forms', () => {
    const i2 = buildAliasIndex([{ symbol: 'TCS', name: 'Tata Consultancy Services Limited' }], { TCS: ['TCS'] });
    expect(extractSymbolsByName('TCS wins a large deal', i2)).toContain('TCS');
  });

  it('returns empty when no company is named', () => {
    expect(extractSymbolsByName('Nifty ends flat as FII flows stay muted', idx)).toEqual([]);
  });

  it('caps the number of tags', () => {
    const txt = 'Infosys, HDFC Bank, Bajaj Auto and Reliance Industries all gained';
    expect(extractSymbolsByName(txt, idx, 2)).toHaveLength(2);
  });
});

describe('sibling companies whose names differ only in brackets (AF-20261105-05)', () => {
  const idx = buildAliasIndex([
    { symbol: 'ASIANHOTNR', name: 'Asian Hotels (North) Limited' },
    { symbol: 'AHLEAST', name: 'Asian Hotels (East) Limited' },
    { symbol: 'AHLWEST', name: 'Asian Hotels (West) Limited' },
    { symbol: 'ALPHAGEO', name: 'Alphageo (India) Limited' },
  ]);

  it('tags only the company named', () => {
    expect(extractSymbolsByName('Asian Hotels (East) Ltd: Board Meeting', idx)).toEqual(['AHLEAST']);
  });

  it('does not guess when the text names only the shared part', () => {
    expect(extractSymbolsByName('Asian Hotels shares rise', idx)).toEqual([]);
  });

  it('still drops a bracket that does not distinguish a sibling', () => {
    expect(extractSymbolsByName('Alphageo wins contract', idx)).toEqual(['ALPHAGEO']);
  });
});

describe('a name inside a longer name is not a second company (AF-20261130-04)', () => {
  const idx = buildAliasIndex([
    { symbol: 'LT', name: 'Larsen & Toubro Limited' },
    { symbol: 'LTF', name: 'L&T Finance Limited' },
    { symbol: 'SBIN', name: 'State Bank of India' },
    { symbol: 'SBILIFE', name: 'SBI Life Insurance Company Limited' },
    { symbol: 'SBICARD', name: 'SBI Cards and Payment Services Limited' },
    { symbol: 'SBIFUNDS', name: 'SBI Funds Management Limited' },
    { symbol: 'BANKINDIA', name: 'Bank of India' },
    { symbol: 'UNIONBANK', name: 'Union Bank of India' },
  ], NEWS_ALIAS_OVERRIDES);

  it.each([
    ['L&T Finance quarterly profit rises', ['LTF']],
    ['SBI Life premium income grows', ['SBILIFE']],
    ['SBI Card adds a million users', ['SBICARD']],
    ['SBI Mutual Fund buys a stake', ['SBIFUNDS']],
    ['SBI Securities picks Groww', []],
    ['SBI Securities is upbeat on SBI', ['SBIN']],
    ['Union Bank of India raises capital', ['UNIONBANK']],
    ['State Bank of India raises capital', ['SBIN']],
  ])('%s', (text, expected) => {
    expect(extractSymbolsByName(text, idx)).toEqual(expected);
  });

  it('still tags both when each is named on its own', () => {
    expect(extractSymbolsByName('L&T Finance lends to L&T', idx).sort()).toEqual(['LT', 'LTF']);
    expect(extractSymbolsByName('SBI and Bank of India cut rates', idx).sort()).toEqual(['BANKINDIA', 'SBIN']);
  });

  it('keeps two symbols that share one name', () => {
    const twin = buildAliasIndex(
      [{ symbol: 'A', name: 'Acme Motors Ltd' }, { symbol: 'B', name: 'Zed Ltd' }], { B: ['Acme Motors'] });
    expect(extractSymbolsByName('Acme Motors sales', twin).sort()).toEqual(['A', 'B']);
  });
});

describe('company names that are ordinary words (AF-20261130-04)', () => {
  const idx = buildAliasIndex([
    { symbol: 'TAKE', name: 'TAKE Limited' },
    { symbol: 'URBANCO', name: 'Urban Company Limited' },
    { symbol: 'DELTACORP', name: 'Delta Corp Limited' },
  ], NEWS_ALIAS_OVERRIDES);

  it('does not tag prose that merely uses the word', () => {
    expect(extractSymbolsByName('Take a look at urban demand in the Mahanadi delta', idx)).toEqual([]);
  });

  it('still tags the full company name', () => {
    expect(extractSymbolsByName('Urban Company and Delta Corp rallied', idx).sort()).toEqual(['DELTACORP', 'URBANCO']);
  });
});

describe('the tag cap keeps the companies named first, not the longest names (AF-20261130-04)', () => {
  const idx = buildAliasIndex([
    { symbol: 'TCS', name: 'Tata Consultancy Services Limited' },
    { symbol: 'INFY', name: 'Infosys Limited' },
    { symbol: 'LONG1', name: 'Hindustan Aeronautics Limited' },
    { symbol: 'LONG2', name: 'Samvardhana Motherson Limited' },
    { symbol: 'LONG3', name: 'Adani Green Energy Limited' },
    { symbol: 'LONG4', name: 'Bharat Electronics Limited' },
    { symbol: 'LONG5', name: 'Lalithaa Jewellery Limited' },
  ]);

  it('orders by where each company first appears', () => {
    const text = 'Infosys results today. Also: Hindustan Aeronautics, Samvardhana Motherson, '
      + 'Adani Green Energy, Bharat Electronics and Lalithaa Jewellery';
    expect(extractSymbolsByName(text, idx, 3)).toEqual(['INFY', 'LONG1', 'LONG2']);
  });
});

describe('a group name alone is not the group bank (AF-20261130-04)', () => {
  const idx = buildAliasIndex([
    { symbol: 'ICICIBANK', name: 'ICICI Bank Limited' },
    { symbol: 'ICICIGI', name: 'ICICI Lombard General Insurance Company Limited' },
    { symbol: 'ICICILIFE', name: 'ICICI Life Insurance Limited' },
    { symbol: 'ICICIAMC', name: 'ICICI Prudential Asset Management Company Limited' },
    { symbol: 'KOTAKBANK', name: 'Kotak Mahindra Bank Limited' },
  ], NEWS_ALIAS_OVERRIDES);

  it.each([
    ['ICICI Securities is bullish on the stock', []],
    ['Open an account on Kotak Neo today', []],
    ['ICICI Lombard premium rises', ['ICICIGI']],
    ['ICICI Prudential Life margins improve', ['ICICILIFE']],
    ['ICICI Prudential Mutual Fund launches a scheme', ['ICICIAMC']],
    ['ICICI Bank and Kotak Bank raise rates', ['ICICIBANK', 'KOTAKBANK']],
    ['Kotak Mahindra Bank posts results', ['KOTAKBANK']],
  ])('%s', (text, expected) => {
    expect(extractSymbolsByName(text, idx)).toEqual(expected);
  });
});

describe('the companies split out of Vedanta in June 2026 (AF-20261224-80)', () => {
  const idx = buildAliasIndex([
    { symbol: 'VEDL', name: 'Vedanta Limited' },
    { symbol: 'VAML', name: 'Vedanta Aluminium Metal Limited' },
    { symbol: 'VOGL', name: 'Vedanta Oil and Gas Limited' },
    { symbol: 'VISL', name: 'Vedanta Iron and Steel Limited' },
  ], NEWS_ALIAS_OVERRIDES);

  it.each([
    ['Vedanta Aluminium Buyback: Is It Worth Participating?', ['VAML']],
    ['CFOs of Vedanta Oil & Gas and Vedanta Aluminium resign', ['VOGL', 'VAML']],
    ['Vedanta Iron & Steel wins a mine', ['VISL']],
    ['Vedanta declares interim dividend', ['VEDL']],
  ])('%s', (text, expected) => {
    expect(extractSymbolsByName(text, idx)).toEqual(expected);
  });
});
