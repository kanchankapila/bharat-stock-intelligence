// Read-only: every recurring registration in every BullMQ queue, legacy repeatables and Job Schedulers alike.
import { Queue } from 'bullmq';
import IORedis from 'ioredis';
const connection = { host: process.env.REDIS_HOST || '127.0.0.1', port: +(process.env.REDIS_PORT || 6379), password: process.env.REDIS_PASSWORD || undefined };
const r = new IORedis(connection);
const names = [...new Set((await r.keys('bull:*:meta')).map(k => k.split(':')[1]))].sort();
const out = [];
for (const name of names) {
  const q = new Queue(name, { connection });
  const legacy = typeof q.getRepeatableJobs === 'function' ? await q.getRepeatableJobs(0, -1) : [];
  const sched = typeof q.getJobSchedulers === 'function' ? await q.getJobSchedulers(0, -1) : [];
  for (const j of legacy) out.push({ queue: name, kind: 'legacy', name: j.name, key: j.key, id: j.id ?? null, pattern: j.pattern ?? null, every: j.every ?? null, tz: j.tz ?? null, next: j.next ? new Date(j.next).toISOString() : null });
  for (const j of sched) out.push({ queue: name, kind: 'scheduler', name: j.name, key: j.key, id: j.id ?? null, pattern: j.pattern ?? null, every: j.every ?? null, tz: j.tz ?? null, next: j.next ? new Date(j.next).toISOString() : null, template: j.template ?? null });
  await q.close();
}
r.disconnect();
console.log(JSON.stringify({ captured_at: new Date().toISOString(), queues: names.length, entries: out.length, out }, null, 1));
