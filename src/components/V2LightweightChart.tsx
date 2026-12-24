import React, { useEffect, useRef } from 'react';
import { createChart, IChartApi, ISeriesApi, CandlestickSeries } from 'lightweight-charts';

interface ChartDataPoint {
  time: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume?: number;
}

interface V2LightweightChartProps {
  data: ChartDataPoint[];
  height?: number;
  symbol: string;
}

export const V2LightweightChart: React.FC<V2LightweightChartProps> = ({ data, height = 300, symbol }) => {
  const chartContainerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleSeriesRef = useRef<ISeriesApi<'Candlestick'> | null>(null);

  useEffect(() => {
    if (!chartContainerRef.current) return;

    // Create Chart instance
    const chart = createChart(chartContainerRef.current, {
      width: chartContainerRef.current.clientWidth,
      height: height,
      layout: {
        background: { color: '#ffffff' },
        textColor: '#4a5a65',
      },
      grid: {
        vertLines: { color: '#f4f7f8' },
        horzLines: { color: '#f4f7f8' },
      },
      crosshair: {
        mode: 1, // Normal crosshair
      },
      rightPriceScale: {
        borderColor: '#dde5e9',
      },
      timeScale: {
        borderColor: '#dde5e9',
        timeVisible: true,
      },
    });

    // Add candlestick series
    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: '#15794c',
      downColor: '#bd3529',
      borderDownColor: '#bd3529',
      borderUpColor: '#15794c',
      wickDownColor: '#bd3529',
      wickUpColor: '#15794c',
    });

    chartRef.current = chart;
    candleSeriesRef.current = candleSeries;

    // Handle resize
    const handleResize = () => {
      if (chartContainerRef.current && chartRef.current) {
        chartRef.current.applyOptions({
          width: chartContainerRef.current.clientWidth,
        });
      }
    };
    window.addEventListener('resize', handleResize);

    return () => {
      window.removeEventListener('resize', handleResize);
      chart.remove();
    };
  }, [height]);

  useEffect(() => {
    if (candleSeriesRef.current && data.length > 0) {
      // lightweight-charts needs data sorted by time asc and unique times
      // Convert timestamps to lightweight-charts format (YYYY-MM-DD or Unix timestamp)
      const formatted = data.map((d, index) => {
        // Parse time: if format is not YYYY-MM-DD, generate a sequential day to prevent errors
        let timeVal: any = d.time;
        if (typeof d.time === 'number' || /^\d+$/.test(d.time)) {
          timeVal = typeof d.time === 'number' ? d.time : parseInt(d.time, 10);
        } else if (!/^\d{4}-\d{2}-\d{2}$/.test(d.time)) {
          // Fallback sequential dates sliding back from today
          const totalDays = data.length;
          const date = new Date();
          date.setDate(date.getDate() - (totalDays - index));
          timeVal = date.toISOString().split('T')[0];
        }


        return {
          time: timeVal,
          open: d.open,
          high: d.high,
          low: d.low,
          close: d.close,
        };
      });
      candleSeriesRef.current.setData(formatted);
    }
  }, [data]);

  return (
    <div className="w-full relative glass border border-terminal-border rounded-2xl overflow-hidden p-4 bg-terminal-panel">
      <div className="flex justify-between items-center mb-3">
        <span className="text-xs font-bold text-slate-200 font-mono sentence">{symbol} Real-Time Candle Feed</span>
        <span className="text-[11px] font-bold text-emerald-400 font-mono bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20">60 FPS</span>
      </div>
      <div ref={chartContainerRef} className="w-full" />
    </div>
  );
};
