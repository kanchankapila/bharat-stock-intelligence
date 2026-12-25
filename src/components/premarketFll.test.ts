import { expect, it } from 'vitest';
import { latestFll } from './PremarketPanel';

// getPremarket's fllActivity (MoneyControl) nests one row per day under data.cash, in crores. The
// widget read data.fii_net / data.fii_buy, so on 2026-12-25 it drew four zero bars and a dash
// for both nets while the header above it showed FII -1855.15 Cr and DII 2211.20 Cr.
const payload = { success: 1, data: { cash: [
  { FD_DATE: '2026-12-24', FD_FII_PURCHASE: 7177.25, FD_FII_SALES: 9032.4, FD_FII_NET: -1855.15,
    FD_DII_PURCHASE: 14492.91, FD_DII_SALES: 12281.71, FD_DII_NET: 2211.2, FD_DATE_APP: '24 Dec, 2026' },
  { FD_DATE: '2026-12-23', FD_FII_NET: 14.33, FD_DII_NET: 160.5 },
] } };

it('takes the newest day, in crores', () => {
  expect(latestFll(payload)).toEqual({ date: '24 Dec, 2026', fii_buy: 7177.25, fii_sell: 9032.4, fii_net: -1855.15,
    dii_buy: 14492.91, dii_sell: 12281.71, dii_net: 2211.2 });
});

it('is absent when the feed sends no rows, and keeps a missing figure missing', () => {
  expect(latestFll({ data: { cash: [] } })).toBeNull();
  expect(latestFll(undefined)).toBeNull();
  expect(latestFll({ data: { cash: [{ FD_DATE: '2026-12-24', FD_FII_NET: -5 }] } })).toMatchObject({ fii_net: -5, dii_net: null, fii_buy: null });
});
