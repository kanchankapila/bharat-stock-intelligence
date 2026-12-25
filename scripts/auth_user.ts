// Creates a sign-in account or resets its password. Run it yourself, on this machine:
//   npm run auth:user -- --admin
// The password is typed at a hidden prompt, never passed as an argument (arguments end up in shell history).
// Without --admin the account is a normal one; running it again on an admin without --admin removes admin rights.
import "dotenv/config";
import readline from "node:readline";
import { Writable } from "node:stream";

let hidden = false;
const output = new Writable({ write(chunk, _enc, done) { if (!hidden) process.stdout.write(chunk); done(); } });

async function main() {
  if (!process.stdin.isTTY) throw new Error("Run this in a terminal window: the password has to be typed.");
  const isAdmin = process.argv.includes("--admin");
  const rl = readline.createInterface({ input: process.stdin, output, terminal: true });
  const ask = (question: string, secret = false) => new Promise<string>((resolve) => {
    rl.question(question, (answer) => { hidden = false; if (secret) process.stdout.write("\n"); resolve(answer); });
    hidden = secret;
  });

  // The database module otherwise starts the server's boot-time ALTER TABLE pass, which locks busy production tables.
  process.env.BSI_NO_BOOT_DDL = "1";
  const { setPassword, MIN_PASSWORD } = await import("../src/server/session");
  const email = (await ask("Email: ")).trim();
  if (!/^\S+@\S+$/.test(email)) throw new Error("That is not an email address.");
  const password = await ask(`Password (at least ${MIN_PASSWORD} characters, not shown): `, true);
  if (password !== await ask("Same password again: ", true)) throw new Error("The two passwords are different. Nothing was changed.");
  rl.close();
  const result = await setPassword(email, password, isAdmin);
  console.log(`${result === "created" ? "Account created" : "Password changed, and every open session was signed out"}: ${email}${isAdmin ? " (admin)" : ""}`);
}

main().then(() => process.exit(0), (err) => { console.error((err as Error).message); process.exit(1); });
