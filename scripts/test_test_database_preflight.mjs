import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { testDatabaseConfig, inspectTestDatabase, pgtestDotenv } from './test_database_preflight.mjs';

test('reads only PGTEST_* keys from a .env file, and nothing when it is missing', t => {
  const dir = mkdtempSync(path.join(tmpdir(), 'pgtest-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const file = path.join(dir, '.env');
  writeFileSync(file, 'PGTEST_PORT=5432\nPGTEST_DB=bharat_test\nPOSTGRES_URL=postgresql://production/real\n');
  assert.deepEqual(pgtestDotenv(file), { PGTEST_PORT: '5432', PGTEST_DB: 'bharat_test' });
  assert.deepEqual(pgtestDotenv(`${file}.missing`), {});
});

test('requires an explicit database name and keeps production URL out of the connection', () => {
  assert.throws(() => testDatabaseConfig({}), /PGTEST_DB/);
  assert.throws(() => testDatabaseConfig({ PGTEST_DB: '  ' }), /PGTEST_DB/);
  const config = testDatabaseConfig({ PGTEST_DB: 'separate_test', POSTGRES_URL: 'postgresql://production/real' });
  assert.equal(config.database, 'separate_test');
  assert.equal(config.host, '127.0.0.1');
  assert.equal(config.connectionString, undefined);
});

test('rejects a database with user tables, even when the name looks like a test database', async () => {
  const client = { query: async () => ({ rows: [{ schema_name: 'public', relation_name: 'unified_recommendations' }] }) };
  const result = await inspectTestDatabase(client);
  assert.equal(result.ok, false);
  assert.match(result.reason, /public\.unified_recommendations/);
});

test('an empty user-table inventory passes only this preflight', async () => {
  const client = { query: async () => ({ rows: [] }) };
  assert.equal((await inspectTestDatabase(client)).ok, true);
});

test('database inspection errors cannot be mistaken for an empty target', async () => {
  const client = { query: async () => { throw new Error('permission denied'); } };
  await assert.rejects(inspectTestDatabase(client), /permission denied/);
});
