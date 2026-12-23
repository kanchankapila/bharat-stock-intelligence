import { httpBatchStreamLink } from '@trpc/client';
import superjson from 'superjson';

/**
 * One request per batch, but each answer arrives as soon as it is ready. The plain batch link holds
 * every answer until the slowest query finishes: the main page sends 32 queries together, and one of
 * them took about 30 s.
 */
export const createTrpcLinks = (
  url: string,
  headers: () => Promise<Record<string, string>>,
) => [
  httpBatchStreamLink({
    url,
    // superjson v2 changed serialize() to accept SuperJSONValue instead of unknown,
    // which breaks tRPC's DataTransformer structural type check — cast to any as workaround.
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    transformer: superjson as any,
    headers,
  }),
];
