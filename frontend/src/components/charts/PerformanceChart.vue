<script setup>
import { computed } from "vue";
import { Line } from "vue-chartjs";
import {
  CategoryScale,
  Chart as ChartJS,
  Filler,
  Legend,
  LinearScale,
  LineElement,
  PointElement,
  Title,
  Tooltip,
} from "chart.js";

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler
);

const props = defineProps({
  labels: {
    type: Array,
    required: true,
  },
  clicks: {
    type: Array,
    required: true,
  },
  conversions: {
    type: Array,
    required: true,
  },
});

const chartData = computed(() => ({
  labels: props.labels,
  datasets: [
    {
      label: "Clicks (Simulated)",
      data: props.clicks,
      borderColor: "#2563EB",
      backgroundColor: "#2563EB",
      pointBackgroundColor: "#FFFFFF",
      pointBorderColor: "#2563EB",
      pointBorderWidth: 2,
      borderWidth: 2.4,
      fill: false,
      tension: 0.28,
      pointRadius: 3.5,
      pointHoverRadius: 5,
      yAxisID: "y",
    },
    {
      label: "Conversions (Simulated)",
      data: props.conversions,
      borderColor: "#172554",
      backgroundColor: "#172554",
      pointBackgroundColor: "#FFFFFF",
      pointBorderColor: "#172554",
      pointBorderWidth: 2,
      borderWidth: 2.4,
      fill: false,
      tension: 0.28,
      pointRadius: 3.5,
      pointHoverRadius: 5,
      yAxisID: "y1",
    },
  ],
}));

const chartOptions = {
  responsive: true,
  maintainAspectRatio: false,
  interaction: {
    mode: "index",
    intersect: false,
  },
  plugins: {
    legend: {
      position: "top",
      align: "end",
      labels: {
        usePointStyle: true,
        boxWidth: 8,
        padding: 14,
        color: "#111827",
        font: { size: 12, weight: "600" },
      },
    },
    tooltip: {
      backgroundColor: "#172554",
      titleColor: "#FFFFFF",
      bodyColor: "#F3F4F6",
      borderColor: "#2563EB",
      borderWidth: 1,
      padding: 11,
      cornerRadius: 8,
    },
  },
  scales: {
    x: {
      grid: { display: false },
      border: { color: "#E5E7EB" },
      ticks: { color: "#6B7280", font: { size: 11 } },
    },
    y: {
      type: "linear",
      position: "left",
      border: { display: false },
      grid: { color: "#F3F4F6" },
      ticks: { color: "#6B7280", font: { size: 11 } },
    },
    y1: {
      type: "linear",
      position: "right",
      border: { display: false },
      grid: { drawOnChartArea: false },
      ticks: { color: "#172554", font: { size: 11, weight: "600" } },
    },
  },
};
</script>

<template>
  <div class="chart-box">
    <Line :data="chartData" :options="chartOptions" />
  </div>
</template>

<style scoped>
.chart-box {
  position: relative;
  height: 295px;
  width: 100%;
}
</style>
