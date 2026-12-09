/**
 * Browser-native Web Crypto utilities for AdPilot local-first security (Stage 9E Hardened).
 *
 * Uses built-in Web Crypto APIs only (no external packages):
 * - PBKDF2-HMAC-SHA256 (210,000 iterations) for password hashing, backup encryption keys, and key wrapping
 * - Salted PBKDF2-HMAC-SHA256 (50,000 iterations) with per-folder workspace salt for account lookup digests
 * - AES-256-GCM (random 96-bit IV per write) for workspace files and encrypted backups
 * - Non-extractable (extractable: false) active workspace CryptoKeys in memory/session vault
 */

export const PBKDF2_ITERATIONS = 210000;
export const LOOKUP_PBKDF2_ITERATIONS = 50000;
export const SALT_BYTES = 16;
export const IV_BYTES = 12;

const textEncoder = new TextEncoder();
const textDecoder = new TextDecoder();

function getCryptoApi() {
  const cryptoApi = globalThis.crypto;
  if (!cryptoApi || !cryptoApi.subtle || typeof cryptoApi.getRandomValues !== "function") {
    throw new Error(
      "Web Crypto API (crypto.subtle) is required for local encryption. Use a modern browser over HTTPS or localhost."
    );
  }
  return cryptoApi;
}

export function isWebCryptoSupported() {
  return Boolean(
    globalThis.crypto &&
      globalThis.crypto.subtle &&
      typeof globalThis.crypto.getRandomValues === "function"
  );
}

export function bytesToBase64(bytes) {
  let binary = "";
  for (let i = 0; i < bytes.length; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary);
}

export function base64ToBytes(b64) {
  const binary = atob(b64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

export function bytesToHex(bytes) {
  return Array.from(bytes)
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

export function randomBytes(length) {
  const cryptoApi = getCryptoApi();
  const out = new Uint8Array(length);
  cryptoApi.getRandomValues(out);
  return out;
}

export function generateRandomBase64(numBytes = 32) {
  return bytesToBase64(randomBytes(numBytes));
}

export function constantTimeEqualBytes(a, b) {
  if (!(a instanceof Uint8Array) || !(b instanceof Uint8Array) || a.length !== b.length) {
    return false;
  }
  let diff = 0;
  for (let i = 0; i < a.length; i += 1) {
    diff |= a[i] ^ b[i];
  }
  return diff === 0;
}

export async function sha256Hex(value) {
  const cryptoApi = getCryptoApi();
  const digest = await cryptoApi.subtle.digest("SHA-256", textEncoder.encode(String(value)));
  return bytesToHex(new Uint8Array(digest));
}

async function importPbkdf2BaseKey(secret) {
  const cryptoApi = getCryptoApi();
  return cryptoApi.subtle.importKey(
    "raw",
    textEncoder.encode(String(secret)),
    { name: "PBKDF2" },
    false,
    ["deriveBits", "deriveKey"]
  );
}

/**
 * Derive a salted, stretched account lookup digest bound to the workspace folder salt
 * so registry.json never stores unsalted SHA-256 email digests.
 */
export async function computeWorkspaceLookupDigest(
  normalizedEmail,
  workspaceSaltB64,
  iterations = LOOKUP_PBKDF2_ITERATIONS
) {
  const cryptoApi = getCryptoApi();
  const saltBytes = base64ToBytes(workspaceSaltB64);
  const cleanEmail = String(normalizedEmail || "").trim().toLowerCase();
  const baseKey = await importPbkdf2BaseKey(`adpilot-lookup-v2:${cleanEmail}`);
  const bits = await cryptoApi.subtle.deriveBits(
    {
      name: "PBKDF2",
      salt: saltBytes,
      iterations,
      hash: "SHA-256",
    },
    baseKey,
    256
  );
  return bytesToHex(new Uint8Array(bits));
}

/**
 * Hash a password or recovery secret using PBKDF2-HMAC-SHA256.
 * Never returns or stores the plaintext input.
 */
export async function hashPassword(password, saltB64 = null, iterations = PBKDF2_ITERATIONS) {
  const cryptoApi = getCryptoApi();
  const saltBytes = saltB64 ? base64ToBytes(saltB64) : randomBytes(SALT_BYTES);
  const baseKey = await importPbkdf2BaseKey(password);
  const bits = await cryptoApi.subtle.deriveBits(
    {
      name: "PBKDF2",
      salt: saltBytes,
      iterations,
      hash: "SHA-256",
    },
    baseKey,
    256
  );

  return {
    algorithm: "PBKDF2-SHA256",
    iterations,
    salt: bytesToBase64(saltBytes),
    hash: bytesToBase64(new Uint8Array(bits)),
  };
}

/**
 * Verify a candidate password against a stored PBKDF2 hash object.
 */
export async function verifyPassword(password, storedHashObj) {
  if (
    !password ||
    !storedHashObj ||
    storedHashObj.algorithm !== "PBKDF2-SHA256" ||
    !storedHashObj.salt ||
    !storedHashObj.hash
  ) {
    return false;
  }

  try {
    const derived = await hashPassword(
      password,
      storedHashObj.salt,
      Number(storedHashObj.iterations) || PBKDF2_ITERATIONS
    );
    return constantTimeEqualBytes(base64ToBytes(derived.hash), base64ToBytes(storedHashObj.hash));
  } catch {
    return false;
  }
}

/**
 * Derive a non-extractable 256-bit AES-GCM Key Encryption Key (KEK) from a secret and salt.
 */
async function deriveAesKek(secret, saltBytes, iterations = PBKDF2_ITERATIONS) {
  const cryptoApi = getCryptoApi();
  const baseKey = await importPbkdf2BaseKey(secret);
  return cryptoApi.subtle.deriveKey(
    {
      name: "PBKDF2",
      salt: saltBytes,
      iterations,
      hash: "SHA-256",
    },
    baseKey,
    { name: "AES-GCM", length: 256 },
    false,
    ["encrypt", "decrypt"]
  );
}

/**
 * Generate raw 256-bit workspace key material plus BOTH wrapped envelopes and a
 * runtime non-extractable CryptoKey so raw DEK bytes never remain reachable in session state.
 */
export async function createProvisionedWorkspaceKeys(password, recoveryKey) {
  const rawBytes = randomBytes(32);
  try {
    const extractableKey = await importWorkspaceKeyBytes(rawBytes, true);
    const wrappedByPassword = await wrapWorkspaceKey(extractableKey, password);
    const wrappedByRecovery = await wrapWorkspaceKey(extractableKey, recoveryKey);
    const runtimeKey = await importWorkspaceKeyBytes(rawBytes, false);
    return { runtimeKey, wrappedByPassword, wrappedByRecovery };
  } finally {
    rawBytes.fill(0);
  }
}

export async function generateWorkspaceKey(extractable = false) {
  const rawBytes = randomBytes(32);
  try {
    return await importWorkspaceKeyBytes(rawBytes, extractable);
  } finally {
    rawBytes.fill(0);
  }
}

export async function importWorkspaceKeyBytes(rawBytes, extractable = false) {
  const cryptoApi = getCryptoApi();
  return cryptoApi.subtle.importKey(
    "raw",
    rawBytes,
    { name: "AES-GCM", length: 256 },
    Boolean(extractable),
    ["encrypt", "decrypt"]
  );
}

/**
 * Wrap (encrypt) an extractable workspace DEK using a password- or recovery-derived KEK.
 */
export async function wrapWorkspaceKey(dekKey, secret, iterations = PBKDF2_ITERATIONS) {
  const cryptoApi = getCryptoApi();
  const saltBytes = randomBytes(SALT_BYTES);
  const ivBytes = randomBytes(IV_BYTES);
  const kek = await deriveAesKek(secret, saltBytes, iterations);
  const rawDek = new Uint8Array(await cryptoApi.subtle.exportKey("raw", dekKey));

  try {
    const encrypted = await cryptoApi.subtle.encrypt(
      { name: "AES-GCM", iv: ivBytes },
      kek,
      rawDek
    );

    return {
      kdf: "PBKDF2-SHA256",
      iterations,
      salt: bytesToBase64(saltBytes),
      iv: bytesToBase64(ivBytes),
      ciphertext: bytesToBase64(new Uint8Array(encrypted)),
    };
  } finally {
    rawDek.fill(0);
  }
}

/**
 * Unwrap (decrypt) a workspace DEK using the user's password or recovery key.
 * Defaults to returning a non-extractable runtime CryptoKey (extractable: false).
 */
export async function unwrapWorkspaceKey(wrappedObj, secret, { extractable = false } = {}) {
  if (!wrappedObj?.salt || !wrappedObj?.iv || !wrappedObj?.ciphertext || !secret) {
    throw new Error("Invalid encrypted key envelope or missing passphrase.");
  }
  const cryptoApi = getCryptoApi();
  const kek = await deriveAesKek(
    secret,
    base64ToBytes(wrappedObj.salt),
    Number(wrappedObj.iterations) || PBKDF2_ITERATIONS
  );
  const rawDek = new Uint8Array(
    await cryptoApi.subtle.decrypt(
      { name: "AES-GCM", iv: base64ToBytes(wrappedObj.iv) },
      kek,
      base64ToBytes(wrappedObj.ciphertext)
    )
  );
  try {
    return await importWorkspaceKeyBytes(rawDek, extractable);
  } finally {
    rawDek.fill(0);
  }
}

/**
 * Convert an extractable DEK handle into a non-extractable runtime CryptoKey.
 */
export async function toNonExtractableKey(dekKey) {
  if (!dekKey?.extractable) return dekKey;
  const cryptoApi = getCryptoApi();
  const rawDek = new Uint8Array(await cryptoApi.subtle.exportKey("raw", dekKey));
  try {
    return await importWorkspaceKeyBytes(rawDek, false);
  } finally {
    rawDek.fill(0);
  }
}

/**
 * Encrypt any JSON-serializable payload with AES-256-GCM.
 */
export async function encryptJson(dekKey, payload) {
  const cryptoApi = getCryptoApi();
  const ivBytes = randomBytes(IV_BYTES);
  const encoded = textEncoder.encode(JSON.stringify(payload));
  const encrypted = await cryptoApi.subtle.encrypt(
    { name: "AES-GCM", iv: ivBytes },
    dekKey,
    encoded
  );
  return {
    format: "adpilot-encrypted-v1",
    cipher: "AES-GCM",
    key_bits: 256,
    iv: bytesToBase64(ivBytes),
    ciphertext: bytesToBase64(new Uint8Array(encrypted)),
  };
}

/**
 * Decrypt an AES-256-GCM encrypted envelope back into its original JS object.
 */
export async function decryptJson(dekKey, envelope) {
  if (
    !envelope ||
    envelope.format !== "adpilot-encrypted-v1" ||
    !envelope.iv ||
    !envelope.ciphertext
  ) {
    throw new Error("Unrecognized or corrupted encrypted AdPilot payload.");
  }
  const cryptoApi = getCryptoApi();
  const decrypted = await cryptoApi.subtle.decrypt(
    { name: "AES-GCM", iv: base64ToBytes(envelope.iv) },
    dekKey,
    base64ToBytes(envelope.ciphertext)
  );
  return JSON.parse(textDecoder.decode(new Uint8Array(decrypted)));
}

/**
 * Encrypt an exported account or campaign backup using a user-supplied backup passphrase.
 * Uses PBKDF2-HMAC-SHA256 (210,000 iterations) + AES-256-GCM with fresh salt & IV.
 */
export async function encryptBackupPayload(
  backupPayload,
  backupPassword,
  { backupScope = "account", exportedAt = new Date().toISOString(), meta = {} } = {}
) {
  if (!backupPassword || String(backupPassword).length < 8) {
    throw new Error("Backup encryption password must be at least 8 characters long.");
  }
  const cryptoApi = getCryptoApi();
  const saltBytes = randomBytes(SALT_BYTES);
  const ivBytes = randomBytes(IV_BYTES);
  const key = await deriveAesKek(backupPassword, saltBytes, PBKDF2_ITERATIONS);
  const encoded = textEncoder.encode(JSON.stringify(backupPayload));
  const encrypted = await cryptoApi.subtle.encrypt(
    { name: "AES-GCM", iv: ivBytes },
    key,
    encoded
  );

  return {
    format: "adpilot-encrypted-backup-v1",
    backup_scope: backupScope,
    exported_at: exportedAt,
    kdf: {
      algorithm: "PBKDF2-SHA256",
      iterations: PBKDF2_ITERATIONS,
      salt: bytesToBase64(saltBytes),
    },
    cipher: {
      algorithm: "AES-GCM",
      key_bits: 256,
      iv: bytesToBase64(ivBytes),
    },
    meta: {
      source_account_id: meta.source_account_id || "unknown",
      campaign_count: Number(meta.campaign_count || 0),
    },
    ciphertext: bytesToBase64(new Uint8Array(encrypted)),
  };
}

/**
 * Decrypt an encrypted backup envelope using the provided backup password.
 */
export async function decryptBackupPayload(envelope, backupPassword) {
  if (
    !envelope ||
    envelope.format !== "adpilot-encrypted-backup-v1" ||
    !envelope.kdf?.salt ||
    !envelope.cipher?.iv ||
    !envelope.ciphertext
  ) {
    throw new Error("Invalid or unsupported encrypted backup file structure.");
  }
  if (!backupPassword) {
    throw new Error("Enter the backup password to decrypt this AdPilot backup file.");
  }

  const cryptoApi = getCryptoApi();
  try {
    const key = await deriveAesKek(
      backupPassword,
      base64ToBytes(envelope.kdf.salt),
      Number(envelope.kdf.iterations) || PBKDF2_ITERATIONS
    );
    const decrypted = await cryptoApi.subtle.decrypt(
      { name: "AES-GCM", iv: base64ToBytes(envelope.cipher.iv) },
      key,
      base64ToBytes(envelope.ciphertext)
    );
    return JSON.parse(textDecoder.decode(new Uint8Array(decrypted)));
  } catch {
    throw new Error("Incorrect backup password or corrupted encrypted backup file.");
  }
}

/**
 * Generate a human-readable local recovery key (e.g. ADPILOT-A7F9-3C2B-9E4D-6A12).
 */
export function generateRecoveryKey() {
  const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  const bytes = randomBytes(16);
  const groups = [];
  for (let g = 0; g < 4; g += 1) {
    let chunk = "";
    for (let i = 0; i < 4; i += 1) {
      chunk += alphabet[bytes[g * 4 + i] % alphabet.length];
    }
    groups.push(chunk);
  }
  return `ADPILOT-${groups.join("-")}`;
}
