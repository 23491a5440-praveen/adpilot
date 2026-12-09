import {
  exportAccountBackup,
  exportCampaignBackup,
  inspectBackupFile,
  parseAndValidateBackup,
  restoreBackupIntoCurrentAccount,
} from "../local/localRepository";

function triggerJsonDownload(filename, jsonText) {
  const blob = new Blob([jsonText], { type: "application/json;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

export async function downloadAccountBackup(backupPassword) {
  const result = await exportAccountBackup(backupPassword);
  triggerJsonDownload(result.filename, result.jsonText);
  return result;
}

export async function downloadCampaignBackup(campaignId, backupPassword) {
  const result = await exportCampaignBackup(campaignId, backupPassword);
  triggerJsonDownload(result.filename, result.jsonText);
  return result;
}

export function inspectBackupHeader(rawText) {
  return inspectBackupFile(rawText);
}

export function validateBackupText(rawText, backupPassword = "") {
  return parseAndValidateBackup(rawText, backupPassword);
}

export function restoreValidatedBackup(validatedBackup, options = {}) {
  return restoreBackupIntoCurrentAccount(validatedBackup, options);
}
