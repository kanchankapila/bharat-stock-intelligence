import { z } from "zod";
import { dbAll, dbRun } from "../dbAsync";
import { router, publicProcedure, protectedProcedure } from "../trpc";

// camelCase columns (photoURL, userId, addedAt) are double-quoted so they resolve on both
// SQLite (current) and Postgres (post-cutover, which folds unquoted identifiers to lowercase).

export const userRouter = router({
  // userId is intentionally NOT accepted from the client below — it's derived from the
  // signed-in session (ctx.uid), so one user can never read/write another's watchlist.
  getWatchlist: protectedProcedure
    .query(async ({ ctx }) => {
      const rows = await dbAll<{ symbol: string }>(
        'SELECT symbol FROM watchlist WHERE "userId" = ? ORDER BY "addedAt" DESC',
        [ctx.uid],
      );
      return rows.map(r => r.symbol);
    }),

  getWatchlistDetails: protectedProcedure
    .query(async ({ ctx }) => {
      return dbAll<{ symbol: string; price?: number; name?: string; addedAt: string; source?: string }>(
        'SELECT symbol, price, name, "addedAt", source FROM watchlist WHERE "userId" = ? ORDER BY "addedAt" DESC',
        [ctx.uid],
      );
    }),

  addToWatchlist: protectedProcedure
    .input(z.object({
      symbol: z.string(),
      price: z.number().optional(),
      name: z.string().optional(),
      source: z.string().optional(),
    }))
    .mutation(async ({ input, ctx }) => {
      await dbRun(`
        INSERT INTO watchlist ("userId", symbol, price, name, source)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT("userId", symbol) DO UPDATE SET
          price = coalesce(excluded.price, price),
          name = coalesce(excluded.name, name),
          source = coalesce(excluded.source, source)
      `, [ctx.uid, input.symbol, input.price ?? null, input.name ?? null, input.source ?? null]);
      return { success: true };
    }),

  removeFromWatchlist: protectedProcedure
    .input(z.object({ symbol: z.string() }))
    .mutation(async ({ input, ctx }) => {
      await dbRun('DELETE FROM watchlist WHERE "userId" = ? AND symbol = ?', [ctx.uid, input.symbol]);
      return { success: true };
    }),
});
