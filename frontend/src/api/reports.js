import { computeReportsSummary } from "../local/analyticsEngine";
import { exportLocalReportCsv, getLocalAnalyticsData } from "../local/localRepository";

export function fetchReportsSummary(filters = {}) {
  return getLocalAnalyticsData(computeReportsSummary, filters);
}

export async function downloadReportCsv(reportType, filters = {}) {
  const { filename, csvText } = await exportLocalReportCsv(reportType, filters);

  const blob = new Blob([csvText], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);

  return { filename, csvText };
}
