import { createHmac } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { Page } from "@playwright/test";

export interface DemoAccount {
  role: string;
  user_code: string;
  password: string;
  totp_secret: string | null;
}

const BASE32_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";

function base32Decode(secret: string): Buffer {
  const clean = secret.toUpperCase().replace(/[^A-Z2-7]/g, "");
  let bits = 0;
  let value = 0;
  const bytes: number[] = [];
  for (const char of clean) {
    const index = BASE32_ALPHABET.indexOf(char);
    if (index === -1) continue;
    value = (value << 5) | index;
    bits += 5;
    if (bits >= 8) {
      bytes.push((value >>> (bits - 8)) & 0xff);
      bits -= 8;
    }
  }
  return Buffer.from(bytes);
}

/** Generate an RFC 6238 6-digit TOTP code for a Base32 secret. */
export function generateTotp(secret: string, stepOffset = 0): string {
  const key = base32Decode(secret);
  const counter = Math.floor(Date.now() / 1000 / 30) + stepOffset;
  const msg = Buffer.alloc(8);
  msg.writeBigUInt64BE(BigInt(counter));
  const hmac = createHmac("sha1", key).update(msg).digest();
  const offset = (hmac[hmac.length - 1] ?? 0) & 0x0f;
  const code =
    (((hmac[offset] ?? 0) & 0x7f) << 24) |
    (((hmac[offset + 1] ?? 0) & 0xff) << 16) |
    (((hmac[offset + 2] ?? 0) & 0xff) << 8) |
    ((hmac[offset + 3] ?? 0) & 0xff);
  return String(code % 1_000_000).padStart(6, "0");
}

export function loadDemoAccounts(): Record<string, DemoAccount> {
  const credPath = resolve(process.cwd(), "..", ".runtime", "credentials.json");
  const raw = JSON.parse(readFileSync(credPath, "utf-8")) as {
    accounts: Record<string, DemoAccount>;
  };
  return raw.accounts;
}

export async function signIn(page: Page, userCode: string): Promise<DemoAccount> {
  const accounts = loadDemoAccounts();
  const account = accounts[userCode];
  if (!account) {
    throw new Error(`Demo account ${userCode} not found in frontend/.runtime/credentials.json`);
  }

  await page.goto("/login");
  await page.locator('input[name="identifier"]').fill(account.user_code);
  await page.locator('input[name="password"]').fill(account.password);
  await page.locator('input[name="submit"]').click();

  if (account.totp_secret) {
    await page.waitForURL(/\/mfa\/verify/);
    const code = generateTotp(account.totp_secret);
    await page.locator('input[name="code"]').fill(code);
    await page.locator('input[name="submit"]').click();
  }

  await page.waitForURL((url) => !url.pathname.startsWith("/login") && !url.pathname.startsWith("/mfa"));
  return account;
}
