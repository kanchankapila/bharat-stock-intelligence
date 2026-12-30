import { getStockMapping, resolveMoneycontrolSymbol } from './stockMapping';
import { getMoneycontrolInsights } from './moneycontrolService';
import { fetchMcEarningsForecast, fetchMcHitsMisses, fetchMcValuation, type McHitsMisses } from './mcApiService';

export interface StockInsight {
  swot?: {
    strengths: string[];
    weaknesses: string[];
    opportunities: string[];
    threats: string[];
  };
  essentials?: {
    pe: number;
    sectorPe: number;
    pb: number;
    dividendYield: number;
    marketCap: string;
    faceValue: number;
  };
  technicalTrend?: string;
  analystRating?: {
    consensus: string;
    buy: number;
    hold: number;
    sell: number;
    targetPrice: number;
    ratings: { name: string; value: string }[];
    finalRating: string;
    analystCount: string;
  };
  mcInsights?: any;
  technicalIndicators?: any;
  movingAverages?: any;
  priceForecast?: any;
  estimates?: any;
  stockPriceVolume?: {
    price: {
      YTD: number;
      "1 WEEK": number;
      "1 MONTH": number;
      "3 MONTHS": number;
      "6 MONTHS": number;
      "1 YEAR": number;
      "2 YEARS": number;
      "3 YEARS": number;
      "5 YEARS": number;
    };
    volume: {
      Today: {
        delivery: number;
        cvol: number;
        cvol_display_text: string;
        delivery_display_text: string;
        delivery_tooltip_text: string;
        cvol_tooltip_text: string;
      };
      Yesterday: {
        delivery: number;
        cvol: number;
        cvol_display_text: string;
        delivery_display_text: string;
        delivery_tooltip_text: string;
        cvol_tooltip_text: string;
      };
      "1 Week Avg": {
        delivery: number;
        cvol: number;
        cvol_display_text: string;
        delivery_display_text: string;
        delivery_tooltip_text: string;
        cvol_tooltip_text: string;
      };
      "1 Month Avg": {
        delivery: number;
        cvol: number;
        cvol_display_text: string;
        delivery_display_text: string;
        delivery_tooltip_text: string;
        cvol_tooltip_text: string;
      };
    };
  };
  earningsForecast?: {
    eps: { date: string; high: string; low: string; avg: string; actual: string }[];
    netProfit: { date: string; high: string; low: string; avg: string; actual: string }[];
    revenue: { date: string; high: string; low: string; avg: string; actual: string }[];
    displayLock: string;
  };
  hitsMisses?: McHitsMisses;
  valuation?: {
    list: { heading: string; data: { eps: string; pe: string; bvps: string; pb: string; analyst: string } }[];
    displayLock: string;
  };
}

export async function getStockInsights(query: string): Promise<StockInsight | null> {
  const scId = await resolveMoneycontrolSymbol(query);
  if (!scId) return null;
  
  try {
    const fetchJson = async (url: string) => {
      try {
        const res = await fetch(url, {
          headers: {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
          }
        });
        return res.ok ? await res.json() : null;
      } catch (e) {
        return null;
      }
    };

    const forecast = fetchMcEarningsForecast(scId);
    const [
      swotRes,
      essentialsRes,
      mcInsights,
      techIndRes,
      forecastRes,
      consensusRes,
      earningForecastRes,
      priceVolumeRes,
      hitsMissesRes,
      valuationRes
    ] = await Promise.all([
      fetchJson(`https://api.moneycontrol.com/mcapi/v1/swot/details?scId=${scId}&type=all`),
      fetchJson(`https://api.moneycontrol.com/mcapi/extdata/v2/mc-essentials?scId=${scId}&type=ed&deviceType=W`),
      fetchJson(`https://api.moneycontrol.com/mcapi/extdata/v2/mc-insights?scId=${scId}&type=c&deviceType=W&appVersion=185`),
      fetchJson(`https://priceapi.moneycontrol.com/pricefeed/techindicator/D/${scId}?fields=sentiments,pivotLevels,sma,ema`),
      fetchJson(`https://api.moneycontrol.com/mcapi/v1/stock/estimates/price-forecast?scId=${scId}&ex=N&deviceType=W`),
      fetchJson(`https://api.moneycontrol.com/mcapi/v1/stock/estimates/analyst-rating?deviceType=W&scId=${scId}&ex=N`),
      forecast,
      fetchJson(`https://api.moneycontrol.com/mcapi/v1/stock/price-volume?scId=${scId}&ex=&appVersion=175`),
      forecast.then((f) => fetchMcHitsMisses(scId, undefined, f?.basis)),
      forecast.then((f) => fetchMcValuation(scId, undefined, f?.basis))
    ]);

    const result: StockInsight = {};

    if (swotRes?.success === 1 && swotRes.data) {
      result.swot = {
        strengths: swotRes.data.strengths?.info || [],
        weaknesses: swotRes.data.weaknesses?.info || [],
        opportunities: swotRes.data.opportunities?.info || [],
        threats: swotRes.data.threats?.info || []
      };
    } else if (mcInsights?.success === 1 && mcInsights.data?.swot) {
      result.swot = {
        strengths: mcInsights.data.swot.s || [],
        weaknesses: mcInsights.data.swot.w || [],
        opportunities: mcInsights.data.swot.o || [],
        threats: mcInsights.data.swot.t || []
      };
    }

    if (essentialsRes?.success === 1 && essentialsRes.data) {
        const ed = essentialsRes.data;
        result.essentials = {
            pe: parseFloat(ed.pe) || 0,
            sectorPe: parseFloat(ed.sectorPe) || 0,
            pb: parseFloat(ed.pb) || 0,
            dividendYield: parseFloat(ed.dividendYield) || 0,
            marketCap: ed.marketCap || "N/A",
            faceValue: parseFloat(ed.faceValue) || 0
        };
    }

    if (mcInsights?.success === 1 && mcInsights.data) {
        result.technicalTrend = mcInsights.data.classification?.name;
        result.mcInsights = mcInsights.data;
    }

    if (techIndRes?.code === '200' && techIndRes.data) {
        result.technicalIndicators = techIndRes.data.sentiments;
        result.movingAverages = {
            sma: techIndRes.data.sma,
            ema: techIndRes.data.ema
        };
    }

    if (forecastRes?.success === 1 && forecastRes.data) {
        result.priceForecast = forecastRes.data;
    }

    if (consensusRes?.success === 1 && consensusRes.data) {
        const ratings = consensusRes.data.ratings || [];
        const buyRating = ratings.find((r: any) => r.name === 'Buy');
        const sellRating = ratings.find((r: any) => r.name === 'Sell');
        const holdRating = ratings.find((r: any) => r.name === 'Hold');
        const underperformRating = ratings.find((r: any) => r.name === 'Underperform');
        const outperformRating = ratings.find((r: any) => r.name === 'Outperform');
        
        result.analystRating = {
            consensus: consensusRes.data.finalRating || '',
            buy: parseInt(buyRating?.value || '0'),
            hold: parseInt(holdRating?.value || '0'),
            sell: parseInt(sellRating?.value || '0') + parseInt(underperformRating?.value || '0'),
            targetPrice: 0,
            ratings: ratings,
            finalRating: consensusRes.data.finalRating || '',
            analystCount: consensusRes.data.analystCount || '0'
        };
    }

    if (earningForecastRes) {
        result.earningsForecast = {
            eps: earningForecastRes.eps || [],
            netProfit: earningForecastRes.netProfit || [],
            revenue: earningForecastRes.revenue || [],
            displayLock: earningForecastRes.displayLock || ''
        };
    }

    if (priceVolumeRes?.success === 1 && priceVolumeRes.data?.stock_price_volume_data) {
        result.stockPriceVolume = priceVolumeRes.data.stock_price_volume_data;
    }

    if (hitsMissesRes) {
        result.hitsMisses = hitsMissesRes;
    }

    if (valuationRes) {
        result.valuation = valuationRes;
    }

    return result;
  } catch (error) {
    console.error('Error fetching insights for', scId, error);
    return null;
  }
}

export async function getIndexData(indexId: string) {
  try {
      const response = await fetch(`https://api.moneycontrol.com/mcapi/v1/indices/get-indices-details?indexId=${indexId}`, { signal: AbortSignal.timeout(10000) });
      if (response.ok) {
          const json = await response.json();
          if (json.success === 1) return json.data;
      }
  } catch (e) {
    console.error('Error fetching index data for', indexId, e);
  }

  // Returns null rather than a fallback snapshot. This used to return a hardcoded
  // "NIFTY 50 @ 22450.30" on every failure path, which is reachable from the live
  // indices.getIndexDetails tRPC procedure -- so a failed BANKNIFTY lookup handed the
  // caller a plausible-looking NIFTY 50 quote under the index they actually asked for.
  // Indistinguishable from real data at the call site, which is the whole problem.
  // null matches getStockInsights above and is what the rest of this file already does.
  return null;
}