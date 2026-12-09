/**
 * Local-first encrypted account & campaign repository stored inside the user's
 * selected laptop folder (or OPFS/IndexedDB fallback).
 *
 * Folder layout:
 *   AdPilot/
 *     registry.json
 *     Accounts/
 *       user_account_001/
 *         account.json
 *         profile.json
 *         settings.json
 *         campaigns/
 *           campaign_001/
 *             campaign.json
 *             analytics.json
 *             budget.json
 *             alerts.json
 *             reports/
 *               summary.json
 *         exports/
 *         backups/
 */

import { authStore } from "../stores/auth";
import {
  DEFAULT_PREFERENCES,
  DEFAULT_THRESHOLDS,
  computeBudgetSummary,
  computeCampaignComparison,
  computeOptimizerPlan,
  computeReportsSummary,
  evaluateAlertsForBundle,
  generateReportCsvData,
  getDefaultPlatforms,
} from "./analyticsEngine";
import {
  computeWorkspaceLookupDigest,
  createProvisionedWorkspaceKeys,
  decryptBackupPayload,
  decryptJson,
  encryptBackupPayload,
  encryptJson,
  generateRandomBase64,
  generateRecoveryKey,
  hashPassword,
  sha256Hex,
  unwrapWorkspaceKey,
  verifyPassword,
  wrapWorkspaceKey,
} from "./crypto";
import { storageStore } from "./storageStore";

const REGISTRY_FILE = ["registry.json"];
const WORKSPACE_META_FILE = ["workspace.json"];
const ACCOUNTS_DIR = "Accounts";

function makeError(message, code = "LOCAL_STORAGE_ERROR") {
  const err = new Error(message);
  err.code = code;
  return err;
}

function padNumber(num, digits = 3) {
  return String(num).padStart(digits, "0");
}

function nowIso() {
  return new Date().toISOString();
}

function sanitizeAccountIdCandidate(n) {
  return `user_account_${padNumber(n, 3)}`;
}

function sanitizeCampaignFolderCandidate(n) {
  return `campaign_${padNumber(n, 3)}`;
}

async function ensureConnectedDriver() {
  if (!storageStore.state.initialized) {
    await storageStore.initStorage();
  }
  const driver = storageStore.getDriver();
  if (!driver) {
    if (storageStore.needsReconnect.value) {
      throw makeError(
        "Folder permission was lost or revoked. Click 'Reconnect AdPilot Folder' to restore access.",
        "FOLDER_PERMISSION_REQUIRED"
      );
    }
    throw makeError(
      "No local storage folder selected. Select your AdPilot folder (or browser fallback) first.",
      "FOLDER_NOT_SELECTED"
    );
  }
  return driver;
}

async function requireActiveSession() {
  const driver = await ensureConnectedDriver();
  const user = authStore.currentUser.value;
  const accountId = user?.account_id || storageStore.state.activeAccountId;

  if (!accountId || !authStore.isAuthenticated.value) {
    throw makeError("You are not signed in to a local AdPilot account.", "UNAUTHORIZED");
  }

  const dekKey = await storageStore.getActiveSessionKey(accountId);
  if (!dekKey) {
    throw makeError(
      "Workspace encryption key is locked after reopening the browser. Enter your password to unlock your local folder.",
      "WORKSPACE_LOCKED"
    );
  }

  const accountDirExists = await driver.dirExists([ACCOUNTS_DIR, accountId]);
  if (!accountDirExists) {
    throw makeError(
      `Account folder '${accountId}' was not found in the connected AdPilot folder. Reconnect the correct folder or restore from a backup.`,
      "ACCOUNT_FOLDER_MISSING"
    );
  }

  return { driver, accountId, dekKey, user };
}

async function ensureWorkspaceMeta(driver) {
  const res = await driver.readJsonSafe(WORKSPACE_META_FILE);
  if (res.ok && res.data?.lookup_salt) {
    return res.data;
  }
  if (res.corrupted) {
    storageStore.addCorruptionWarning(
      "workspace.json was corrupted; lookup will fall back to direct account verification."
    );
  }
  const freshMeta = {
    version: 1,
    lookup_salt: generateRandomBase64(32),
    created_at: nowIso(),
  };
  await driver.writeJsonSafe(WORKSPACE_META_FILE, freshMeta);
  return freshMeta;
}

async function readRegistrySafe(driver) {
  const res = await driver.readJsonSafe(REGISTRY_FILE);
  if (res.ok && res.data && Array.isArray(res.data.accounts)) {
    return res.data;
  }
  if (res.corrupted) {
    storageStore.addCorruptionWarning(
      "registry.json was corrupted; scanning Accounts folders directly without deleting any account data."
    );
  }

  // Reconstruct non-destructively by scanning existing Accounts/*/account.json
  const dirs = await driver.listDirs([ACCOUNTS_DIR]);
  const accounts = [];
  for (const dirName of dirs) {
    const accRes = await driver.readJsonSafe([ACCOUNTS_DIR, dirName, "account.json"]);
    if (accRes.ok && (accRes.data?.lookup_digest || accRes.data?.email_hash)) {
      accounts.push({
        account_id: accRes.data.account_id || dirName,
        ...(accRes.data.lookup_digest
          ? { lookup_digest: accRes.data.lookup_digest, lookup_version: 2 }
          : { email_hash: accRes.data.email_hash, lookup_version: 1 }),
        created_at: accRes.data.created_at || nowIso(),
      });
    }
  }
  return { version: 2, accounts };
}

async function writeRegistrySafe(driver, registry) {
  await driver.writeJsonSafe(REGISTRY_FILE, {
    version: 2,
    accounts: registry.accounts || [],
  });
}

async function allocateUniqueAccountFolder(driver, registry) {
  const existingDirs = new Set(await driver.listDirs([ACCOUNTS_DIR]));
  for (const entry of registry.accounts || []) {
    if (entry.account_id) existingDirs.add(entry.account_id);
  }

  let seq = 1;
  while (existingDirs.has(sanitizeAccountIdCandidate(seq))) {
    seq += 1;
  }
  return {
    accountId: sanitizeAccountIdCandidate(seq),
    numericUserId: seq,
  };
}

async function findAccountRecordByEmail(driver, normalizedEmail) {
  const wsMeta = await ensureWorkspaceMeta(driver);
  const lookupDigest = await computeWorkspaceLookupDigest(normalizedEmail, wsMeta.lookup_salt);
  const legacyEmailHash = await sha256Hex(normalizedEmail);
  const registry = await readRegistrySafe(driver);

  const candidateIds = new Set();
  for (const item of registry.accounts || []) {
    if (
      item.account_id &&
      ((item.lookup_digest && item.lookup_digest === lookupDigest) ||
        (item.email_hash && item.email_hash === legacyEmailHash))
    ) {
      candidateIds.add(item.account_id);
    }
  }
  // Scan Accounts directories if not indexed (handles missing/stale registry)
  const allDirs = await driver.listDirs([ACCOUNTS_DIR]);
  for (const d of allDirs) {
    candidateIds.add(d);
  }

  for (const accountId of candidateIds) {
    const accRes = await driver.readJsonSafe([ACCOUNTS_DIR, accountId, "account.json"]);
    if (accRes.corrupted) {
      storageStore.addCorruptionWarning(
        `Account metadata in ${accountId}/account.json appears corrupted.`
      );
      continue;
    }
    if (!accRes.ok || !accRes.data) continue;
    const matchesV2 = accRes.data.lookup_digest && accRes.data.lookup_digest === lookupDigest;
    const matchesLegacy = !accRes.data.lookup_digest && accRes.data.email_hash === legacyEmailHash;
    if (matchesV2 || matchesLegacy) {
      return {
        accountId,
        accountData: accRes.data,
        registry,
        lookupDigest,
        needsLookupUpgrade: Boolean(matchesLegacy),
      };
    }
  }

  return {
    accountId: null,
    accountData: null,
    registry,
    lookupDigest,
    needsLookupUpgrade: false,
  };
}

async function upgradeLegacyLookupDigest(driver, accountId, accountData, registry, lookupDigest) {
  const upgradedAccount = { ...accountData };
  delete upgradedAccount.email_hash;
  upgradedAccount.lookup_version = 2;
  upgradedAccount.lookup_digest = lookupDigest;
  upgradedAccount.updated_at = nowIso();
  await driver.writeJsonSafe([ACCOUNTS_DIR, accountId, "account.json"], upgradedAccount);

  const updatedEntries = (registry.accounts || []).filter((e) => e.account_id !== accountId);
  updatedEntries.push({
    account_id: accountId,
    lookup_digest: lookupDigest,
    lookup_version: 2,
    created_at: upgradedAccount.created_at || nowIso(),
  });
  await writeRegistrySafe(driver, { version: 2, accounts: updatedEntries });
  return upgradedAccount;
}

async function readEncryptedJson(driver, segments, dekKey, fallbackValue = null) {
  const fileRes = await driver.readJsonSafe(segments);
  if (!fileRes.ok) {
    if (fileRes.corrupted) {
      storageStore.addCorruptionWarning(
        `Corrupted file detected at ${segments.join("/")}. Preserved file on disk without overwriting.`
      );
    } else if (fileRes.missing) {
      storageStore.addCorruptionWarning(
        `Missing expected file at ${segments.join("/")}. Loaded safe defaults cleanly.`
      );
    }
    return { ok: false, missing: Boolean(fileRes.missing), corrupted: Boolean(fileRes.corrupted), data: fallbackValue };
  }

  const raw = fileRes.data;
  if (raw && raw.format === "adpilot-encrypted-v1") {
    try {
      const decrypted = await decryptJson(dekKey, raw);
      return { ok: true, data: decrypted };
    } catch {
      storageStore.addCorruptionWarning(
        `Unable to decrypt ${segments.join("/")} (invalid key or modified ciphertext).`
      );
      return { ok: false, corrupted: true, data: fallbackValue };
    }
  }

  if (raw && raw.encrypted?.format === "adpilot-encrypted-v1") {
    try {
      const decrypted = await decryptJson(dekKey, raw.encrypted);
      return { ok: true, data: decrypted, envelopeMeta: raw };
    } catch {
      storageStore.addCorruptionWarning(
        `Unable to decrypt ${segments.join("/")} (invalid key or modified ciphertext).`
      );
      return { ok: false, corrupted: true, data: fallbackValue };
    }
  }

  return { ok: true, data: raw };
}

function defaultSettingsObject() {
  return {
    preferences: { ...DEFAULT_PREFERENCES },
    thresholds: { ...DEFAULT_THRESHOLDS },
    platforms: getDefaultPlatforms(),
    updated_at: nowIso(),
  };
}

async function loadAccountSettings(driver, accountId, dekKey) {
  const res = await readEncryptedJson(
    driver,
    [ACCOUNTS_DIR, accountId, "settings.json"],
    dekKey,
    defaultSettingsObject()
  );
  const data = res.data || defaultSettingsObject();
  return {
    preferences: { ...DEFAULT_PREFERENCES, ...(data.preferences || {}) },
    thresholds: { ...DEFAULT_THRESHOLDS, ...(data.thresholds || {}) },
    platforms:
      Array.isArray(data.platforms) && data.platforms.length > 0
        ? data.platforms
        : getDefaultPlatforms(),
    updated_at: data.updated_at || nowIso(),
  };
}

async function saveAccountSettings(driver, accountId, dekKey, settingsObj) {
  const payload = {
    preferences: { ...DEFAULT_PREFERENCES, ...(settingsObj.preferences || {}) },
    thresholds: { ...DEFAULT_THRESHOLDS, ...(settingsObj.thresholds || {}) },
    platforms:
      Array.isArray(settingsObj.platforms) && settingsObj.platforms.length > 0
        ? settingsObj.platforms
        : getDefaultPlatforms(),
    updated_at: nowIso(),
  };
  const encrypted = await encryptJson(dekKey, payload);
  await driver.writeJsonSafe([ACCOUNTS_DIR, accountId, "settings.json"], encrypted);
  return payload;
}

async function loadCampaignBundle(driver, accountId, dekKey, campaignFolder) {
  const base = [ACCOUNTS_DIR, accountId, "campaigns", campaignFolder];
  const campRes = await readEncryptedJson(driver, [...base, "campaign.json"], dekKey, null);
  if (!campRes.ok || !campRes.data) {
    return null;
  }
  const metricsRes = await readEncryptedJson(driver, [...base, "analytics.json"], dekKey, {
    metrics: [],
  });
  const alertsRes = await readEncryptedJson(driver, [...base, "alerts.json"], dekKey, {
    alerts: [],
  });
  const budgetRes = await readEncryptedJson(driver, [...base, "budget.json"], dekKey, null);

  return {
    campaignFolder,
    campaign: {
      ...campRes.data,
      campaign_folder: campaignFolder,
    },
    metrics: Array.isArray(metricsRes.data?.metrics) ? metricsRes.data.metrics : [],
    alerts: Array.isArray(alertsRes.data?.alerts) ? alertsRes.data.alerts : [],
    budget: budgetRes.data || null,
  };
}

async function loadAllCampaignBundles(driver, accountId, dekKey) {
  const dirs = await driver.listDirs([ACCOUNTS_DIR, accountId, "campaigns"]);
  const bundles = [];
  for (const folder of dirs) {
    const bundle = await loadCampaignBundle(driver, accountId, dekKey, folder);
    if (bundle) {
      bundles.push(bundle);
    }
  }
  bundles.sort((a, b) => Number(a.campaign.id) - Number(b.campaign.id));
  return bundles;
}

async function syncCampaignDerivedFiles(driver, accountId, dekKey, targetBundle, allBundles, settings) {
  const folder = targetBundle.campaignFolder;
  const base = [ACCOUNTS_DIR, accountId, "campaigns", folder];

  // Budget snapshot + optimizer recommendation for this campaign
  const optimizerPlan = computeOptimizerPlan(allBundles);
  const rec =
    optimizerPlan.recommendations.find(
      (r) => Number(r.campaign_id) === Number(targetBundle.campaign.id)
    ) || null;
  const budgetSummary = computeBudgetSummary([targetBundle]);
  await driver.writeJsonSafe(
    [...base, "budget.json"],
    await encryptJson(dekKey, {
      campaign_id: targetBundle.campaign.id,
      total_budget: targetBundle.campaign.total_budget,
      daily_budget: targetBundle.campaign.daily_budget,
      budget_utilization_pct: budgetSummary.budget_utilization_pct,
      recommendation: rec,
      updated_at: nowIso(),
    })
  );

  // Evaluate alerts for this campaign and persist alerts.json
  const evaluated = evaluateAlertsForBundle(targetBundle, settings.thresholds);
  targetBundle.alerts = evaluated.alerts;
  await driver.writeJsonSafe(
    [...base, "alerts.json"],
    await encryptJson(dekKey, {
      campaign_id: targetBundle.campaign.id,
      alerts: evaluated.alerts,
      updated_at: nowIso(),
    })
  );

  // Campaign report snapshot in reports/summary.json
  const campComparison = computeCampaignComparison([targetBundle]);
  await driver.ensureDir([...base, "reports"]);
  await driver.writeJsonSafe(
    [...base, "reports", "summary.json"],
    await encryptJson(dekKey, {
      campaign_id: targetBundle.campaign.id,
      report: campComparison.campaigns[0] || null,
      generated_at: nowIso(),
    })
  );
}

/* ===========================
 * PUBLIC LOCAL AUTHENTICATION
 * =========================== */

export async function registerLocalAccount({ full_name, email, password }) {
  const driver = await ensureConnectedDriver();
  const cleanedName = String(full_name || "").trim();
  const normalizedEmail = String(email || "").trim().toLowerCase();

  if (cleanedName.length < 2) {
    throw makeError("Full name must be at least 2 characters.", "VALIDATION_ERROR");
  }
  if (!normalizedEmail || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(normalizedEmail)) {
    throw makeError("Please enter a valid email address.", "VALIDATION_ERROR");
  }
  if (!password || password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
    throw makeError("Password must be at least 8 characters with letters and numbers.", "VALIDATION_ERROR");
  }

  await driver.ensureDir([ACCOUNTS_DIR]);
  const lookup = await findAccountRecordByEmail(driver, normalizedEmail);
  if (lookup.accountData) {
    throw makeError("An account with this email address already exists in your AdPilot folder.", "CONFLICT");
  }

  // Ensure any previous account session state is scrubbed before creating a new account
  storageStore.clearActiveSessionKey();

  const { accountId, numericUserId } = await allocateUniqueAccountFolder(driver, lookup.registry);
  const createdAt = nowIso();
  const passwordHash = await hashPassword(password);
  const recoveryKey = generateRecoveryKey();
  const recoveryHash = await hashPassword(recoveryKey);
  const {
    runtimeKey: dekKey,
    wrappedByPassword,
    wrappedByRecovery,
  } = await createProvisionedWorkspaceKeys(password, recoveryKey);

  const profilePayload = {
    id: numericUserId,
    account_id: accountId,
    full_name: cleanedName,
    email: normalizedEmail,
    is_active: true,
    created_at: createdAt,
  };

  const accountEnvelope = {
    version: 2,
    lookup_version: 2,
    user_id: numericUserId,
    account_id: accountId,
    lookup_digest: lookup.lookupDigest,
    password_hash: passwordHash,
    recovery_hash: recoveryHash,
    crypto: {
      cipher: "AES-GCM",
      key_bits: 256,
      wrapped_dek_password: wrappedByPassword,
      wrapped_dek_recovery: wrappedByRecovery,
    },
    encrypted_identity: await encryptJson(dekKey, {
      full_name: cleanedName,
      email: normalizedEmail,
    }),
    is_active: true,
    created_at: createdAt,
    updated_at: createdAt,
  };

  const base = [ACCOUNTS_DIR, accountId];
  await driver.ensureDir([...base, "campaigns"]);
  await driver.ensureDir([...base, "exports"]);
  await driver.ensureDir([...base, "backups"]);

  await driver.writeJsonSafe([...base, "account.json"], accountEnvelope, { overwrite: false });
  await driver.writeJsonSafe([...base, "profile.json"], await encryptJson(dekKey, profilePayload), {
    overwrite: false,
  });
  await saveAccountSettings(driver, accountId, dekKey, defaultSettingsObject());

  const updatedRegistry = {
    version: 2,
    accounts: [
      ...(lookup.registry.accounts || []),
      {
        account_id: accountId,
        lookup_digest: accountEnvelope.lookup_digest,
        lookup_version: 2,
        created_at: createdAt,
      },
    ],
  };
  await writeRegistrySafe(driver, updatedRegistry);

  await storageStore.setActiveSessionKey(dekKey, accountId);
  storageStore.setPendingRecoveryKey(recoveryKey, accountId);

  const token = `local_${accountId}_${Date.now()}`;
  return {
    access_token: token,
    token_type: "local-session",
    expires_in: 86400,
    recovery_key: recoveryKey,
    user: profilePayload,
  };
}

export async function loginLocalAccount({ email, password }) {
  const driver = await ensureConnectedDriver();
  storageStore.clearCorruptionWarnings();
  const normalizedEmail = String(email || "").trim().toLowerCase();
  if (!normalizedEmail || !password) {
    throw makeError("Email and password are required.", "AUTH_ERROR");
  }

  const {
    accountId,
    accountData: foundAccountData,
    registry,
    lookupDigest,
    needsLookupUpgrade,
  } = await findAccountRecordByEmail(driver, normalizedEmail);
  let accountData = foundAccountData;
  if (!accountData || !accountId) {
    throw makeError("Invalid email or password.", "AUTH_ERROR");
  }

  const valid = await verifyPassword(password, accountData.password_hash);
  if (!valid) {
    throw makeError("Invalid email or password.", "AUTH_ERROR");
  }

  if (accountData.is_active === false) {
    throw makeError("This local account is inactive.", "AUTH_ERROR");
  }

  // Clear previous account session key material cleanly before activating the logged-in account
  storageStore.clearActiveSessionKey();

  let dekKey;
  try {
    dekKey = await unwrapWorkspaceKey(accountData.crypto?.wrapped_dek_password, password, {
      extractable: false,
    });
  } catch {
    throw makeError("Unable to decrypt your workspace key. Verify your password or use Recovery Key.", "AUTH_ERROR");
  }

  if (needsLookupUpgrade) {
    accountData = await upgradeLegacyLookupDigest(driver, accountId, accountData, registry, lookupDigest);
  }

  const profileRes = await readEncryptedJson(
    driver,
    [ACCOUNTS_DIR, accountId, "profile.json"],
    dekKey,
    null
  );
  let identity = profileRes.data;
  if (!identity && accountData.encrypted_identity) {
    identity = {
      id: accountData.user_id || 1,
      account_id: accountId,
      ...(await decryptJson(dekKey, accountData.encrypted_identity)),
      is_active: true,
      created_at: accountData.created_at,
    };
  }
  if (!identity) {
    throw makeError("Local profile could not be read or decrypted.", "CORRUPTED_ACCOUNT");
  }

  await storageStore.setActiveSessionKey(dekKey, accountId);

  return {
    access_token: `local_${accountId}_${Date.now()}`,
    token_type: "local-session",
    expires_in: 86400,
    user: identity,
  };
}

export async function unlockCurrentWorkspace(password) {
  const driver = await ensureConnectedDriver();
  const user = authStore.currentUser.value;
  const accountId = user?.account_id;
  if (!accountId) {
    throw makeError("No active account session found. Please sign in.", "UNAUTHORIZED");
  }
  const accRes = await driver.readJsonSafe([ACCOUNTS_DIR, accountId, "account.json"]);
  if (!accRes.ok || !accRes.data) {
    throw makeError("Account metadata file was not found in this folder.", "ACCOUNT_FOLDER_MISSING");
  }
  const valid = await verifyPassword(password, accRes.data.password_hash);
  if (!valid) {
    throw makeError("Incorrect password.", "AUTH_ERROR");
  }
  const dekKey = await unwrapWorkspaceKey(accRes.data.crypto?.wrapped_dek_password, password, {
    extractable: false,
  });
  await storageStore.setActiveSessionKey(dekKey, accountId);
  return true;
}

export async function logoutLocalAccount() {
  storageStore.clearActiveSessionKey();
  storageStore.clearCorruptionWarnings();
  return { message: "Signed out of local workspace cleanly." };
}

export async function getLocalCurrentUser() {
  const { driver, accountId, dekKey } = await requireActiveSession();
  const res = await readEncryptedJson(driver, [ACCOUNTS_DIR, accountId, "profile.json"], dekKey, null);
  if (res.ok && res.data) {
    return res.data;
  }
  return authStore.currentUser.value;
}

export async function recoverLocalAccountWithKey({ email, recovery_key, new_password }) {
  const driver = await ensureConnectedDriver();
  const normalizedEmail = String(email || "").trim().toLowerCase();
  const cleanRecoveryKey = String(recovery_key || "").trim().toUpperCase();

  if (!normalizedEmail || !cleanRecoveryKey) {
    throw makeError("Email address and Local Recovery Key are required.", "VALIDATION_ERROR");
  }
  if (
    !new_password ||
    new_password.length < 8 ||
    !/[A-Za-z]/.test(new_password) ||
    !/\d/.test(new_password)
  ) {
    throw makeError("New password must be at least 8 characters with letters and numbers.", "VALIDATION_ERROR");
  }

  const {
    accountId,
    accountData: foundAccountData,
    registry,
    lookupDigest,
    needsLookupUpgrade,
  } = await findAccountRecordByEmail(driver, normalizedEmail);
  let accountData = foundAccountData;
  if (!accountData || !accountId) {
    throw makeError("No matching local account was found in the connected folder.", "NOT_FOUND");
  }

  const validRecovery = await verifyPassword(cleanRecoveryKey, accountData.recovery_hash);
  if (!validRecovery) {
    throw makeError("Invalid Local Recovery Key.", "AUTH_ERROR");
  }

  const extractableDek = await unwrapWorkspaceKey(
    accountData.crypto?.wrapped_dek_recovery,
    cleanRecoveryKey,
    { extractable: true }
  );
  const updatedPasswordHash = await hashPassword(new_password);
  const rewrappedPasswordDek = await wrapWorkspaceKey(extractableDek, new_password);

  accountData.password_hash = updatedPasswordHash;
  accountData.crypto.wrapped_dek_password = rewrappedPasswordDek;
  if (needsLookupUpgrade) {
    accountData = await upgradeLegacyLookupDigest(driver, accountId, accountData, registry, lookupDigest);
  } else {
    accountData.updated_at = nowIso();
  }

  await driver.writeJsonSafe([ACCOUNTS_DIR, accountId, "account.json"], accountData);
  storageStore.clearActiveSessionKey();
  authStore.clearSession("");

  return {
    message:
      "Password reset locally inside your AdPilot folder without uploading any data. Sign in with your new password.",
  };
}

export async function regenerateLocalRecoveryKey(currentPassword) {
  const { driver, accountId } = await requireActiveSession();
  const accRes = await driver.readJsonSafe([ACCOUNTS_DIR, accountId, "account.json"]);
  if (!accRes.ok || !accRes.data) {
    throw makeError("Account file could not be read.", "CORRUPTED_ACCOUNT");
  }
  const accountData = accRes.data;
  const valid = await verifyPassword(currentPassword, accountData.password_hash);
  if (!valid) {
    throw makeError("Incorrect current password.", "AUTH_ERROR");
  }
  const extractableDek = await unwrapWorkspaceKey(
    accountData.crypto?.wrapped_dek_password,
    currentPassword,
    { extractable: true }
  );
  const newRecoveryKey = generateRecoveryKey();
  accountData.recovery_hash = await hashPassword(newRecoveryKey);
  accountData.crypto.wrapped_dek_recovery = await wrapWorkspaceKey(extractableDek, newRecoveryKey);
  accountData.updated_at = nowIso();
  await driver.writeJsonSafe([ACCOUNTS_DIR, accountId, "account.json"], accountData);
  storageStore.setPendingRecoveryKey(newRecoveryKey, accountId);
  return { recovery_key: newRecoveryKey };
}

/* ===========================
 * CAMPAIGN FOLDER CRUD
 * =========================== */

export async function listLocalCampaigns({
  page = 1,
  pageSize = 10,
  platform = "",
  status = "",
  search = "",
} = {}) {
  const { driver, accountId, dekKey } = await requireActiveSession();
  const bundles = await loadAllCampaignBundles(driver, accountId, dekKey);
  let items = bundles.map((b) => b.campaign);

  if (platform) {
    items = items.filter((c) => c.platform?.code === platform);
  }
  if (status) {
    items = items.filter((c) => c.status === status);
  }
  if (search && search.trim()) {
    const q = search.trim().toLowerCase();
    items = items.filter((c) => c.name.toLowerCase().includes(q));
  }

  items.sort((a, b) => Number(b.id) - Number(a.id));

  const total = items.length;
  const safePageSize = Math.max(1, Number(pageSize) || 10);
  const totalPages = total > 0 ? Math.ceil(total / safePageSize) : 0;
  const safePage = Math.max(1, Number(page) || 1);
  const offset = (safePage - 1) * safePageSize;

  return {
    items: items.slice(offset, offset + safePageSize),
    pagination: {
      total,
      page: safePage,
      page_size: safePageSize,
      total_pages: totalPages,
      has_next: safePage < totalPages,
      has_prev: safePage > 1 && totalPages > 0,
    },
  };
}

export async function getLocalCampaign(campaignId) {
  const { driver, accountId, dekKey } = await requireActiveSession();
  const bundles = await loadAllCampaignBundles(driver, accountId, dekKey);
  const match = bundles.find((b) => Number(b.campaign.id) === Number(campaignId));
  if (!match) {
    throw makeError(`Campaign with ID ${campaignId} was not found in your local account.`, "NOT_FOUND");
  }
  return match.campaign;
}

export async function createLocalCampaign(payload) {
  const { driver, accountId, dekKey } = await requireActiveSession();
  const settings = await loadAccountSettings(driver, accountId, dekKey);
  const platform = settings.platforms.find((p) => Number(p.id) === Number(payload.platform_id));
  if (!platform) {
    throw makeError(`Advertising platform with ID ${payload.platform_id} was not found.`, "NOT_FOUND");
  }
  if (!platform.is_active) {
    throw makeError(`Advertising platform '${platform.name}' is inactive and cannot be used.`, "VALIDATION_ERROR");
  }

  const name = String(payload.name || "").trim();
  if (!name) {
    throw makeError("Campaign name is required.", "VALIDATION_ERROR");
  }
  const totalBudget = Number(payload.total_budget);
  const dailyBudget = Number(payload.daily_budget);
  if (!(totalBudget > 0) || !(dailyBudget > 0)) {
    throw makeError("Budgets must be greater than 0.", "VALIDATION_ERROR");
  }
  if (dailyBudget > totalBudget) {
    throw makeError("Daily budget must not exceed total budget.", "VALIDATION_ERROR");
  }
  if (payload.end_date < payload.start_date) {
    throw makeError("End date must not be earlier than start date.", "VALIDATION_ERROR");
  }

  const existingBundles = await loadAllCampaignBundles(driver, accountId, dekKey);
  const existingDirs = new Set(await driver.listDirs([ACCOUNTS_DIR, accountId, "campaigns"]));

  let nextNumericId =
    existingBundles.reduce((max, b) => Math.max(max, Number(b.campaign.id || 0)), 0) + 1;
  while (existingDirs.has(sanitizeCampaignFolderCandidate(nextNumericId))) {
    nextNumericId += 1;
  }

  const campaignFolder = sanitizeCampaignFolderCandidate(nextNumericId);
  const timestamp = nowIso();
  const campaignObj = {
    id: nextNumericId,
    campaign_folder: campaignFolder,
    account_id: accountId,
    name,
    platform_id: platform.id,
    platform: {
      id: platform.id,
      code: platform.code,
      name: platform.name,
      is_active: platform.is_active,
    },
    objective: payload.objective || "conversions",
    status: payload.status || "draft",
    total_budget: totalBudget.toFixed(2),
    daily_budget: dailyBudget.toFixed(2),
    start_date: payload.start_date,
    end_date: payload.end_date,
    created_at: timestamp,
    updated_at: timestamp,
  };

  const base = [ACCOUNTS_DIR, accountId, "campaigns", campaignFolder];
  await driver.ensureDir([...base, "reports"]);

  await driver.writeJsonSafe(
    [...base, "campaign.json"],
    {
      campaign_id: campaignFolder,
      numeric_id: nextNumericId,
      updated_at: timestamp,
      encrypted: await encryptJson(dekKey, campaignObj),
    },
    { overwrite: false }
  );

  const initialMetrics = Array.isArray(payload.initial_metrics) ? payload.initial_metrics : [];
  await driver.writeJsonSafe(
    [...base, "analytics.json"],
    await encryptJson(dekKey, { campaign_id: nextNumericId, metrics: initialMetrics }),
    { overwrite: false }
  );

  const newBundle = {
    campaignFolder,
    campaign: campaignObj,
    metrics: initialMetrics,
    alerts: [],
  };
  const allBundles = [...existingBundles, newBundle];
  await syncCampaignDerivedFiles(driver, accountId, dekKey, newBundle, allBundles, settings);

  return campaignObj;
}

export async function updateLocalCampaign(campaignId, payload) {
  const { driver, accountId, dekKey } = await requireActiveSession();
  const settings = await loadAccountSettings(driver, accountId, dekKey);
  const bundles = await loadAllCampaignBundles(driver, accountId, dekKey);
  const targetBundle = bundles.find((b) => Number(b.campaign.id) === Number(campaignId));
  if (!targetBundle) {
    throw makeError(`Campaign with ID ${campaignId} was not found.`, "NOT_FOUND");
  }

  const c = { ...targetBundle.campaign };
  if (payload.platform_id !== undefined && payload.platform_id !== null) {
    const plat = settings.platforms.find((p) => Number(p.id) === Number(payload.platform_id));
    if (!plat) {
      throw makeError(`Advertising platform with ID ${payload.platform_id} was not found.`, "NOT_FOUND");
    }
    if (!plat.is_active) {
      throw makeError(`Advertising platform '${plat.name}' is inactive and cannot be used.`, "VALIDATION_ERROR");
    }
    c.platform_id = plat.id;
    c.platform = { id: plat.id, code: plat.code, name: plat.name, is_active: plat.is_active };
  }
  if (payload.name !== undefined) {
    const clean = String(payload.name).trim();
    if (!clean) throw makeError("Campaign name must not be empty.", "VALIDATION_ERROR");
    c.name = clean;
  }
  if (payload.objective !== undefined) c.objective = payload.objective;
  if (payload.status !== undefined) c.status = payload.status;
  if (payload.total_budget !== undefined) c.total_budget = Number(payload.total_budget).toFixed(2);
  if (payload.daily_budget !== undefined) c.daily_budget = Number(payload.daily_budget).toFixed(2);
  if (payload.start_date !== undefined) c.start_date = payload.start_date;
  if (payload.end_date !== undefined) c.end_date = payload.end_date;

  if (Number(c.daily_budget) > Number(c.total_budget)) {
    throw makeError("Daily budget must not exceed total budget.", "VALIDATION_ERROR");
  }
  if (c.end_date < c.start_date) {
    throw makeError("End date must not be earlier than start date.", "VALIDATION_ERROR");
  }
  c.updated_at = nowIso();
  targetBundle.campaign = c;

  const base = [ACCOUNTS_DIR, accountId, "campaigns", targetBundle.campaignFolder];
  await driver.writeJsonSafe([...base, "campaign.json"], {
    campaign_id: targetBundle.campaignFolder,
    numeric_id: c.id,
    updated_at: c.updated_at,
    encrypted: await encryptJson(dekKey, c),
  });

  await syncCampaignDerivedFiles(driver, accountId, dekKey, targetBundle, bundles, settings);
  return c;
}

export async function addLocalCampaignMetric(campaignId, metricInput) {
  const { driver, accountId, dekKey } = await requireActiveSession();
  const settings = await loadAccountSettings(driver, accountId, dekKey);
  const bundles = await loadAllCampaignBundles(driver, accountId, dekKey);
  const targetBundle = bundles.find((b) => Number(b.campaign.id) === Number(campaignId));
  if (!targetBundle) {
    throw makeError(`Campaign with ID ${campaignId} was not found.`, "NOT_FOUND");
  }

  const entry = {
    recorded_date: metricInput.recorded_date || nowIso().slice(0, 10),
    impressions: Math.max(0, Number(metricInput.impressions || 0)),
    clicks: Math.max(0, Number(metricInput.clicks || 0)),
    conversions: Math.max(0, Number(metricInput.conversions || 0)),
    spend: Number(Math.max(0, Number(metricInput.spend || 0))).toFixed(2),
    revenue: Number(Math.max(0, Number(metricInput.revenue || 0))).toFixed(2),
    is_simulated: Boolean(metricInput.is_simulated),
    recorded_at: nowIso(),
  };

  targetBundle.metrics = [...(targetBundle.metrics || []), entry];
  const base = [ACCOUNTS_DIR, accountId, "campaigns", targetBundle.campaignFolder];
  await driver.writeJsonSafe(
    [...base, "analytics.json"],
    await encryptJson(dekKey, {
      campaign_id: targetBundle.campaign.id,
      metrics: targetBundle.metrics,
    })
  );

  await syncCampaignDerivedFiles(driver, accountId, dekKey, targetBundle, bundles, settings);
  return entry;
}

export async function deleteLocalCampaign(campaignId) {
  const { driver, accountId, dekKey } = await requireActiveSession();
  const bundles = await loadAllCampaignBundles(driver, accountId, dekKey);
  const targetBundle = bundles.find((b) => Number(b.campaign.id) === Number(campaignId));
  if (!targetBundle) {
    throw makeError(`Campaign with ID ${campaignId} was not found.`, "NOT_FOUND");
  }

  await driver.removeDir([ACCOUNTS_DIR, accountId, "campaigns", targetBundle.campaignFolder]);
  return null;
}

/* ===========================
 * ANALYTICS / OPTIMIZER / ALERTS / REPORTS
 * =========================== */

export async function getLocalAnalyticsData(computeFn, filters = {}) {
  const { driver, accountId, dekKey } = await requireActiveSession();
  const bundles = await loadAllCampaignBundles(driver, accountId, dekKey);
  return computeFn(bundles, filters);
}

export async function getLocalAlerts({
  severity = "",
  campaignId = "",
  isRead = "",
  evaluate = true,
} = {}) {
  const { driver, accountId, dekKey } = await requireActiveSession();
  const settings = await loadAccountSettings(driver, accountId, dekKey);
  const bundles = await loadAllCampaignBundles(driver, accountId, dekKey);

  if (evaluate) {
    for (const bundle of bundles) {
      const { alerts, createdCount } = evaluateAlertsForBundle(bundle, settings.thresholds);
      if (createdCount > 0) {
        bundle.alerts = alerts;
        await driver.writeJsonSafe(
          [ACCOUNTS_DIR, accountId, "campaigns", bundle.campaignFolder, "alerts.json"],
          await encryptJson(dekKey, {
            campaign_id: bundle.campaign.id,
            alerts,
            updated_at: nowIso(),
          })
        );
      }
    }
  }

  const allAlerts = bundles.flatMap((b) => b.alerts || []);
  const totalUnreadAll = allAlerts.filter((a) => !a.is_read).length;

  let filtered = [...allAlerts];
  if (severity) {
    filtered = filtered.filter((a) => a.severity === severity);
  }
  if (campaignId) {
    filtered = filtered.filter((a) => Number(a.campaign_id) === Number(campaignId));
  }
  if (isRead !== "" && isRead !== null && isRead !== undefined) {
    const wanted = isRead === true || isRead === "true";
    filtered = filtered.filter((a) => Boolean(a.is_read) === wanted);
  }

  filtered.sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)));

  const includesSimulated = bundles.some((b) => (b.metrics || []).some((m) => m.is_simulated));
  return {
    alerts: filtered,
    total: filtered.length,
    unread_count: totalUnreadAll,
    includes_simulated_data: includesSimulated,
    data_source_note: includesSimulated
      ? "Alerts are evaluated locally from simulated advertising performance metrics (is_simulated=true)."
      : "Alerts are evaluated locally from campaign and performance files in your AdPilot folder.",
  };
}

export async function evaluateAllLocalAlerts() {
  const { driver, accountId, dekKey } = await requireActiveSession();
  const settings = await loadAccountSettings(driver, accountId, dekKey);
  const bundles = await loadAllCampaignBundles(driver, accountId, dekKey);

  let createdCount = 0;
  for (const bundle of bundles) {
    const res = evaluateAlertsForBundle(bundle, settings.thresholds);
    if (res.createdCount > 0) {
      createdCount += res.createdCount;
      bundle.alerts = res.alerts;
      await driver.writeJsonSafe(
        [ACCOUNTS_DIR, accountId, "campaigns", bundle.campaignFolder, "alerts.json"],
        await encryptJson(dekKey, {
          campaign_id: bundle.campaign.id,
          alerts: res.alerts,
          updated_at: nowIso(),
        })
      );
    }
  }

  const alerts = bundles
    .flatMap((b) => b.alerts || [])
    .sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)));

  return {
    created_count: createdCount,
    total_alerts: alerts.length,
    alerts,
  };
}

export async function markLocalAlertRead(alertId, isRead = true) {
  const { driver, accountId, dekKey } = await requireActiveSession();
  const bundles = await loadAllCampaignBundles(driver, accountId, dekKey);

  for (const bundle of bundles) {
    const idx = (bundle.alerts || []).findIndex((a) => Number(a.id) === Number(alertId));
    if (idx !== -1) {
      const updated = { ...bundle.alerts[idx], is_read: Boolean(isRead) };
      bundle.alerts[idx] = updated;
      await driver.writeJsonSafe(
        [ACCOUNTS_DIR, accountId, "campaigns", bundle.campaignFolder, "alerts.json"],
        await encryptJson(dekKey, {
          campaign_id: bundle.campaign.id,
          alerts: bundle.alerts,
          updated_at: nowIso(),
        })
      );
      return updated;
    }
  }
  throw makeError(`Alert with ID ${alertId} was not found.`, "NOT_FOUND");
}

export async function exportLocalReportCsv(reportType, filters = {}) {
  const { driver, accountId, dekKey } = await requireActiveSession();
  const bundles = await loadAllCampaignBundles(driver, accountId, dekKey);
  const { filename, csvText } = generateReportCsvData(bundles, reportType, filters);

  // Persist exported CSV inside user's local account exports/ folder as well
  await driver.ensureDir([ACCOUNTS_DIR, accountId, "exports"]);
  await driver.writeTextFile([ACCOUNTS_DIR, accountId, "exports", filename], csvText);

  return { filename, csvText };
}

/* ===========================
 * SETTINGS & PLATFORMS
 * =========================== */

export async function fetchLocalSettings() {
  const { driver, accountId, dekKey } = await requireActiveSession();
  const settings = await loadAccountSettings(driver, accountId, dekKey);
  return {
    preferences: settings.preferences,
    thresholds: settings.thresholds,
    persistence_mode: storageStore.state.mode || "fs_access",
    persistence_note:
      "Settings are stored encrypted (AES-256-GCM) inside your account folder's settings.json on your device. Currency affects display formatting only.",
    updated_at: settings.updated_at,
  };
}

export async function saveLocalSettings(payload) {
  const { driver, accountId, dekKey } = await requireActiveSession();
  const existing = await loadAccountSettings(driver, accountId, dekKey);

  const warnPct = Number(payload?.thresholds?.budget_warning_pct ?? existing.thresholds.budget_warning_pct);
  const critPct = Number(payload?.thresholds?.budget_critical_pct ?? existing.thresholds.budget_critical_pct);
  if (warnPct >= critPct) {
    throw makeError("Budget warning threshold must be lower than budget critical threshold.", "VALIDATION_ERROR");
  }

  const saved = await saveAccountSettings(driver, accountId, dekKey, {
    preferences: payload.preferences || existing.preferences,
    thresholds: payload.thresholds || existing.thresholds,
    platforms: existing.platforms,
  });

  return {
    preferences: saved.preferences,
    thresholds: saved.thresholds,
    persistence_mode: storageStore.state.mode || "fs_access",
    persistence_note:
      "Settings saved persistently and encrypted in your local account folder (settings.json).",
    updated_at: saved.updated_at,
  };
}

export async function fetchLocalPlatforms() {
  const { driver, accountId, dekKey } = await requireActiveSession();
  const settings = await loadAccountSettings(driver, accountId, dekKey);
  const bundles = await loadAllCampaignBundles(driver, accountId, dekKey);

  const countByPlatform = new Map();
  for (const b of bundles) {
    const pid = Number(b.campaign.platform_id);
    countByPlatform.set(pid, (countByPlatform.get(pid) || 0) + 1);
  }

  const platforms = settings.platforms.map((p) => ({
    ...p,
    campaign_count: countByPlatform.get(Number(p.id)) || 0,
  }));

  return { platforms, total: platforms.length };
}

export async function toggleLocalPlatformStatus(platformId, isActive) {
  const { driver, accountId, dekKey } = await requireActiveSession();
  const settings = await loadAccountSettings(driver, accountId, dekKey);
  const bundles = await loadAllCampaignBundles(driver, accountId, dekKey);

  const idx = settings.platforms.findIndex((p) => Number(p.id) === Number(platformId));
  if (idx === -1) {
    throw makeError(`Platform with ID ${platformId} was not found.`, "NOT_FOUND");
  }
  settings.platforms[idx] = {
    ...settings.platforms[idx],
    is_active: Boolean(isActive),
  };
  await saveAccountSettings(driver, accountId, dekKey, settings);

  const count = bundles.filter((b) => Number(b.campaign.platform_id) === Number(platformId)).length;
  return {
    ...settings.platforms[idx],
    campaign_count: count,
  };
}

/* ===========================
 * BACKUP & RESTORE (LOCAL ONLY)
 * =========================== */

export async function exportAccountBackup(backupPassword) {
  if (!backupPassword || String(backupPassword).length < 8) {
    throw makeError(
      "Backup encryption password must be at least 8 characters long.",
      "VALIDATION_ERROR"
    );
  }
  const { driver, accountId, dekKey } = await requireActiveSession();
  const profileRes = await readEncryptedJson(driver, [ACCOUNTS_DIR, accountId, "profile.json"], dekKey, {});
  const settings = await loadAccountSettings(driver, accountId, dekKey);
  const bundles = await loadAllCampaignBundles(driver, accountId, dekKey);

  const dataSection = {
    account_id: accountId,
    profile: profileRes.data || {},
    settings: {
      preferences: settings.preferences,
      thresholds: settings.thresholds,
      platforms: settings.platforms,
    },
    campaigns: bundles.map((b) => ({
      campaign: b.campaign,
      metrics: b.metrics || [],
      alerts: b.alerts || [],
    })),
  };

  const checksum = await sha256Hex(JSON.stringify(dataSection));
  const exportedAt = nowIso();
  const innerBackupPayload = {
    format: "adpilot-account-backup-v1",
    exported_at: exportedAt,
    checksum_sha256: checksum,
    data: dataSection,
  };

  const encryptedEnvelope = await encryptBackupPayload(innerBackupPayload, backupPassword, {
    backupScope: "account",
    exportedAt,
    meta: {
      source_account_id: accountId,
      campaign_count: dataSection.campaigns.length,
    },
  });

  const safeStamp = exportedAt.replace(/[:.]/g, "-").slice(0, 19);
  const filename = `adpilot_${accountId}_encrypted_backup_${safeStamp}.adpilot.json`;
  const jsonText = JSON.stringify(encryptedEnvelope, null, 2);

  await driver.ensureDir([ACCOUNTS_DIR, accountId, "backups"]);
  await driver.writeTextFile([ACCOUNTS_DIR, accountId, "backups", filename], jsonText);

  return {
    filename,
    jsonText,
    encrypted: true,
    summary: {
      account_id: accountId,
      campaign_count: dataSection.campaigns.length,
      metric_count: dataSection.campaigns.reduce((s, c) => s + (c.metrics?.length || 0), 0),
    },
  };
}

export async function exportCampaignBackup(campaignId, backupPassword) {
  if (!backupPassword || String(backupPassword).length < 8) {
    throw makeError(
      "Backup encryption password must be at least 8 characters long.",
      "VALIDATION_ERROR"
    );
  }
  const { driver, accountId, dekKey } = await requireActiveSession();
  const bundles = await loadAllCampaignBundles(driver, accountId, dekKey);
  const target = bundles.find((b) => Number(b.campaign.id) === Number(campaignId));
  if (!target) {
    throw makeError(`Campaign with ID ${campaignId} was not found.`, "NOT_FOUND");
  }

  const dataSection = {
    source_account_id: accountId,
    campaigns: [
      {
        campaign: target.campaign,
        metrics: target.metrics || [],
        alerts: target.alerts || [],
      },
    ],
  };
  const checksum = await sha256Hex(JSON.stringify(dataSection));
  const exportedAt = nowIso();
  const innerBackupPayload = {
    format: "adpilot-campaign-backup-v1",
    exported_at: exportedAt,
    checksum_sha256: checksum,
    data: dataSection,
  };

  const encryptedEnvelope = await encryptBackupPayload(innerBackupPayload, backupPassword, {
    backupScope: "campaign",
    exportedAt,
    meta: {
      source_account_id: accountId,
      campaign_count: 1,
    },
  });

  const safeStamp = exportedAt.replace(/[:.]/g, "-").slice(0, 19);
  const filename = `adpilot_${target.campaignFolder}_encrypted_backup_${safeStamp}.adpilot.json`;
  const jsonText = JSON.stringify(encryptedEnvelope, null, 2);

  await driver.ensureDir([ACCOUNTS_DIR, accountId, "backups"]);
  await driver.writeTextFile([ACCOUNTS_DIR, accountId, "backups", filename], jsonText);

  return { filename, jsonText, encrypted: true };
}

export function inspectBackupFile(rawText) {
  let parsed;
  try {
    parsed = JSON.parse(rawText);
  } catch {
    throw makeError("Backup file is not valid JSON.", "INVALID_BACKUP");
  }

  if (parsed?.format === "adpilot-encrypted-backup-v1") {
    return {
      format: parsed.format,
      encrypted: true,
      legacy_plaintext: false,
      backup_scope: parsed.backup_scope || "account",
      exported_at: parsed.exported_at || "",
      source_account_id: parsed.meta?.source_account_id || "unknown",
      campaign_count: parsed.meta?.campaign_count ?? 0,
    };
  }

  if (["adpilot-account-backup-v1", "adpilot-campaign-backup-v1"].includes(parsed?.format)) {
    return {
      format: parsed.format,
      encrypted: false,
      legacy_plaintext: true,
      backup_scope: parsed.format === "adpilot-campaign-backup-v1" ? "campaign" : "account",
      exported_at: parsed.exported_at || "",
      source_account_id: parsed.data?.account_id || parsed.data?.source_account_id || "unknown",
      campaign_count: Array.isArray(parsed.data?.campaigns) ? parsed.data.campaigns.length : 0,
    };
  }

  throw makeError(
    "Unsupported or invalid AdPilot backup format. Expected adpilot-encrypted-backup-v1 or legacy v1 backup.",
    "INVALID_BACKUP"
  );
}

export async function parseAndValidateBackup(rawText, backupPassword = "") {
  let parsed;
  try {
    parsed = JSON.parse(rawText);
  } catch {
    throw makeError("Backup file is not valid JSON.", "INVALID_BACKUP");
  }

  let isEncrypted = false;
  let innerPayload = parsed;

  if (parsed?.format === "adpilot-encrypted-backup-v1") {
    isEncrypted = true;
    innerPayload = await decryptBackupPayload(parsed, backupPassword);
  }

  if (
    !innerPayload ||
    !["adpilot-account-backup-v1", "adpilot-campaign-backup-v1"].includes(innerPayload.format) ||
    !innerPayload.data ||
    !Array.isArray(innerPayload.data.campaigns)
  ) {
    throw makeError(
      "Unsupported or invalid AdPilot backup payload.",
      "INVALID_BACKUP"
    );
  }

  if (innerPayload.checksum_sha256) {
    const computed = await sha256Hex(JSON.stringify(innerPayload.data));
    if (computed !== innerPayload.checksum_sha256) {
      throw makeError(
        "Backup integrity checksum verification failed. File may be corrupted or altered.",
        "INVALID_BACKUP"
      );
    }
  }

  for (const entry of innerPayload.data.campaigns) {
    const c = entry?.campaign;
    if (!c || !c.name || !(Number(c.total_budget) > 0) || !c.start_date || !c.end_date) {
      throw makeError("Backup contains a campaign record missing required fields.", "INVALID_BACKUP");
    }
  }

  return {
    format: parsed.format,
    inner_format: innerPayload.format,
    encrypted: isEncrypted,
    legacy_plaintext: !isEncrypted,
    exported_at: innerPayload.exported_at || parsed.exported_at || "",
    source_account_id:
      innerPayload.data.account_id || innerPayload.data.source_account_id || "unknown",
    has_settings: Boolean(innerPayload.data.settings),
    campaign_count: innerPayload.data.campaigns.length,
    metric_count: innerPayload.data.campaigns.reduce(
      (sum, item) => sum + (Array.isArray(item.metrics) ? item.metrics.length : 0),
      0
    ),
    raw: innerPayload,
  };
}

export async function restoreBackupIntoCurrentAccount(
  validatedBackup,
  { restoreSettings = false, skipDuplicates = true } = {}
) {
  const { driver, accountId, dekKey } = await requireActiveSession();
  const data = validatedBackup?.raw?.data;
  if (!data || !Array.isArray(data.campaigns)) {
    throw makeError("Validated backup payload is required before restore.", "INVALID_BACKUP");
  }

  let settingsRestored = false;
  if (restoreSettings && data.settings) {
    await saveAccountSettings(driver, accountId, dekKey, data.settings);
    settingsRestored = true;
  }

  const existingBundles = await loadAllCampaignBundles(driver, accountId, dekKey);
  const existingSignatures = new Set(
    existingBundles.map(
      (b) => `${b.campaign.name}::${b.campaign.start_date}::${b.campaign.end_date}`
    )
  );

  let importedCampaigns = 0;
  let skippedDuplicates = 0;

  for (const item of data.campaigns) {
    const c = item.campaign;
    const sig = `${c.name}::${c.start_date}::${c.end_date}`;
    if (skipDuplicates && existingSignatures.has(sig)) {
      skippedDuplicates += 1;
      continue;
    }

    const created = await createLocalCampaign({
      name: c.name,
      platform_id: Number(c.platform_id || c.platform?.id || 1),
      objective: c.objective || "conversions",
      status: c.status || "draft",
      total_budget: Number(c.total_budget).toFixed(2),
      daily_budget: Number(c.daily_budget || c.total_budget).toFixed(2),
      start_date: c.start_date,
      end_date: c.end_date,
      initial_metrics: Array.isArray(item.metrics) ? item.metrics : [],
    });

    if (Array.isArray(item.alerts) && item.alerts.length > 0) {
      const updatedBundles = await loadAllCampaignBundles(driver, accountId, dekKey);
      const createdBundle = updatedBundles.find((b) => Number(b.campaign.id) === Number(created.id));
      if (createdBundle) {
        const mergedAlerts = item.alerts.map((a) => ({
          ...a,
          campaign_id: created.id,
          campaign_name: created.name,
        }));
        const existingTypes = new Set(mergedAlerts.map((a) => a.alert_type));
        for (const a of createdBundle.alerts || []) {
          if (!existingTypes.has(a.alert_type)) mergedAlerts.push(a);
        }
        await driver.writeJsonSafe(
          [ACCOUNTS_DIR, accountId, "campaigns", createdBundle.campaignFolder, "alerts.json"],
          await encryptJson(dekKey, {
            campaign_id: created.id,
            alerts: mergedAlerts,
            updated_at: nowIso(),
          })
        );
      }
    }

    existingSignatures.add(sig);
    importedCampaigns += 1;
  }

  return {
    imported_campaigns: importedCampaigns,
    skipped_duplicates: skippedDuplicates,
    settings_restored: settingsRestored,
  };
}
