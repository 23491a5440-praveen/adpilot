import { reactive } from "vue";

export const displayPreferences = reactive({
  currency: "USD",
  dateFormat: "YYYY-MM-DD",
});

export function applyDisplayPreferences({ currency, date_format } = {}) {
  if (currency) displayPreferences.currency = currency;
  if (date_format) displayPreferences.dateFormat = date_format;
}

export function formatCurrency(value, currencyOverride = null) {
  const num = Number(value || 0);
  const currency = currencyOverride || displayPreferences.currency || "USD";
  const locale = currency === "INR" ? "en-IN" : "en-US";
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency,
    maximumFractionDigits: 2,
  }).format(num);
}

export function formatDateValue(isoDate) {
  if (!isoDate) return "";
  const parts = String(isoDate).slice(0, 10).split("-");
  if (parts.length !== 3) return isoDate;
  const [year, month, day] = parts;
  if (displayPreferences.dateFormat === "DD/MM/YYYY") {
    return `${day}/${month}/${year}`;
  }
  if (displayPreferences.dateFormat === "MM/DD/YYYY") {
    return `${month}/${day}/${year}`;
  }
  return `${year}-${month}-${day}`;
}

export function formatNumber(value) {
  const num = Number(value || 0);
  return new Intl.NumberFormat("en-US").format(num);
}

export function formatPercent(value, decimals = 1) {
  const num = Number(value || 0);
  return `${num.toFixed(decimals)}%`;
}

export function formatPlatformLabel(codeOrName) {
  const map = {
    google_ads: "Google Ads",
    instagram: "Instagram",
    youtube: "YouTube",
  };
  return map[codeOrName] || codeOrName || "Unknown";
}

export function formatStatusLabel(status) {
  if (!status) return "Unknown";
  return status.charAt(0).toUpperCase() + status.slice(1);
}
