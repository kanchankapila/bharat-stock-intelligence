import { isNseMarketOpen } from './timeFormat';
import { trpc } from './trpc';

/** Whether NSE is trading now, from the exchange's own status, so a holiday reads as closed. The weekday clock decides until it arrives. */
export function useMarketOpen(): boolean {
  const { data } = trpc.getMarketSession.useQuery(undefined, { refetchInterval: 60_000, staleTime: 60_000, refetchOnWindowFocus: false });
  return data?.isOpen ?? isNseMarketOpen();
}
