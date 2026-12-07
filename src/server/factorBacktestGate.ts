let tail = Promise.resolve();

export function withFactorBacktestSlot<T>(run: () => Promise<T>): Promise<T> {
  const result = tail.then(run);
  tail = result.then(() => undefined, () => undefined);
  return result;
}
