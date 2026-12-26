import crypto from "node:crypto";
import type { Express, Request, Response } from "express";
import { dbGet, dbRun, dbTransaction } from "./dbAsync";
import { makeRateLimiter } from "./internalAuth";

const SCRYPT = { N: 32768, r: 8, p: 3, maxmem: 64 * 1024 * 1024 };
const SESSION_DAYS = 30;
const COOKIE = "bsi_session";
export const MIN_PASSWORD = 12;
const MAX_PASSWORD = 200;

export class AuthError extends Error {}
export interface SessionUser { uid: string; email: string; name: string | null; isAdmin: boolean }

const sha256 = (s: string) => crypto.createHash("sha256").update(s).digest("hex");

const scrypt = (password: string, salt: Buffer) => new Promise<Buffer>((resolve, reject) =>
  crypto.scrypt(password, salt, 32, SCRYPT, (err, key) => (err ? reject(err) : resolve(key))));

export async function hashPassword(password: string, salt: Buffer = crypto.randomBytes(16)): Promise<string> {
  return `s1$${salt.toString("base64")}$${(await scrypt(password, salt)).toString("base64")}`;
}

async function passwordMatches(password: string, stored: string): Promise<boolean> {
  const actual = Buffer.from(await hashPassword(password, Buffer.from(stored.split("$")[1], "base64")));
  const expected = Buffer.from(stored);
  return actual.length === expected.length && crypto.timingSafeEqual(actual, expected);
}

// An unknown email costs the same hash as a wrong password, so timing does not reveal which emails exist.
const DUMMY_HASH = `s1$${Buffer.alloc(16).toString("base64")}$${Buffer.alloc(32).toString("base64")}`;

function readSessionToken(cookieHeader: string | undefined): string | undefined {
  for (const part of (cookieHeader ?? "").split(";")) {
    const [name, value] = part.trim().split("=");
    if (name === COOKIE && value) return value;
  }
  return undefined;
}

/** The signed-in user for a request's Cookie header. Throws AuthError when there is no live session. */
export async function verifySession(cookieHeader: string | undefined): Promise<SessionUser> {
  const token = readSessionToken(cookieHeader);
  if (!token) throw new AuthError("Not signed in");
  const user = await dbGet<SessionUser>(
    `SELECT u.id AS "uid", u.email, u.name, u.is_admin AS "isAdmin"
       FROM user_sessions s JOIN users u ON u.id = s.user_id
      WHERE s.token_hash = ? AND s.expires_at > now()`,
    [sha256(token)],
  );
  if (!user) throw new AuthError("Session expired");
  return user;
}

/** Checks the password and opens a session; null when the email or password is wrong. Only the token's hash is stored. */
export async function login(email: string, password: string): Promise<{ token: string; user: SessionUser } | null> {
  const row = await dbGet<SessionUser & { hash: string | null }>(
    `SELECT id AS "uid", email, name, is_admin AS "isAdmin", password_hash AS "hash"
       FROM users WHERE lower(email) = lower(?)`,
    [email.trim()],
  );
  const ok = await passwordMatches(password, row?.hash ?? DUMMY_HASH);
  if (!row?.hash || !ok) return null;
  const token = crypto.randomBytes(32).toString("base64url");
  await dbRun("DELETE FROM user_sessions WHERE expires_at <= now()");
  await dbRun(
    "INSERT INTO user_sessions (token_hash, user_id, expires_at) VALUES (?, ?, now() + make_interval(days => ?::int))",
    [sha256(token), row.uid, SESSION_DAYS],
  );
  return { token, user: { uid: row.uid, email: row.email, name: row.name, isAdmin: row.isAdmin } };
}

/** Creates the account or resets its password. A reset signs out every open session of that account. */
export async function setPassword(email: string, password: string, isAdmin: boolean): Promise<"created" | "updated"> {
  if (password.length < MIN_PASSWORD || password.length > MAX_PASSWORD) {
    throw new Error(`The password must be ${MIN_PASSWORD} to ${MAX_PASSWORD} characters.`);
  }
  const hash = await hashPassword(password);
  return dbTransaction(async (tx) => {
    const existing = await tx.get<{ id: string }>("SELECT id FROM users WHERE lower(email) = lower(?)", [email.trim()]);
    if (existing) {
      await tx.run("UPDATE users SET password_hash = ?, is_admin = ?, updated_at = now() WHERE id = ?", [hash, isAdmin, existing.id]);
      await tx.run("DELETE FROM user_sessions WHERE user_id = ?", [existing.id]);
      return "updated";
    }
    await tx.run("INSERT INTO users (id, email, password_hash, is_admin) VALUES (?, ?, ?, ?)",
      [crypto.randomUUID(), email.trim(), hash, isAdmin]);
    return "created";
  });
}

/** Browsers send Origin on every POST; another site's page must not sign anyone in or out here. */
function sameOrigin(req: Request): boolean {
  const origin = req.headers.origin;
  if (!origin) return true;
  try { return new URL(origin).host === req.headers.host; } catch { return false; }
}

const cookieOptions = (req: Request) => ({
  httpOnly: true,
  sameSite: "strict" as const,
  path: "/",
  secure: req.secure, // served over plain http on this machine, where browsers drop a Secure cookie
});

/**
 * Plain routes, not tRPC: the client's streaming batch link sends response headers before a procedure finishes, so a
 * procedure cannot set a cookie. There is no sign-up route on purpose: the server listens on every network interface,
 * so accounts are made only by `npm run auth:user` on this machine.
 */
export function registerAuthRoutes(app: Express): void {
  const loginLimited = makeRateLimiter({ windowMs: 15 * 60_000, max: 10 });

  app.post("/api/auth/login", async (req: Request, res: Response) => {
    if (!sameOrigin(req)) { res.status(403).json({ error: "Wrong origin." }); return; }
    if (loginLimited(req)) { res.status(429).json({ error: "Too many attempts. Wait 15 minutes and try again." }); return; }
    const { email, password } = req.body ?? {};
    if (typeof email !== "string" || typeof password !== "string" || password.length > MAX_PASSWORD) {
      res.status(400).json({ error: "Enter your email and password." }); return;
    }
    try {
      const result = await login(email, password);
      if (!result) { res.status(401).json({ error: "Wrong email or password." }); return; }
      res.cookie(COOKIE, result.token, { ...cookieOptions(req), maxAge: SESSION_DAYS * 86_400_000 });
      res.json({ user: result.user });
    } catch (err) {
      console.error("[AUTH] login failed:", (err as Error).message);
      res.status(500).json({ error: "Sign-in is not available right now." });
    }
  });

  app.post("/api/auth/logout", async (req: Request, res: Response) => {
    if (!sameOrigin(req)) { res.status(403).json({ error: "Wrong origin." }); return; }
    try {
      const token = readSessionToken(req.headers.cookie);
      if (token) await dbRun("DELETE FROM user_sessions WHERE token_hash = ?", [sha256(token)]);
      res.clearCookie(COOKIE, cookieOptions(req));
      res.json({ user: null });
    } catch (err) {
      console.error("[AUTH] logout failed:", (err as Error).message);
      res.status(500).json({ error: "Sign-out failed. Try again." });
    }
  });

  app.get("/api/auth/me", async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store");
    try {
      res.json({ user: await verifySession(req.headers.cookie) });
    } catch (err) {
      if (err instanceof AuthError) { res.json({ user: null }); return; }
      console.error("[AUTH] session check failed:", (err as Error).message);
      res.status(500).json({ error: "Sign-in is not available right now." });
    }
  });
}
