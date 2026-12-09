<script setup>
import { computed } from "vue";
import { Bar } from "vue-chartjs";
import {
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Legend,
  LinearScale,
  Title,
  Tooltip,
} from "chart.js";

ChartJS.register(
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend
);

const props = defineProps({
  items: {
    type: Array,
    required: true,
  },
});

const chartData = computed(() => ({
  labels: props.items.map((item) => item.name),
  datasets: [
    {
      label: "Allocated Budget ($)",
      data: props.items.map((item) => item.allocated),
      backgroundColor: "#172554",
      borderRadius: 6,
      maxBarThickness: 30,
      barPercentage: 0.72,
      categoryPercentage: 0.68,
    },
    {
      label: "Simulated Spend ($)",
      data: props.items.map((item) => item.spent),
      backgroundColor: "#2563EB",
      borderRadius: 6,
      maxBarThickness: 30,
      barPercentage: 0.72,
      categoryPercentage: 0.68,
    },
  ],
}));

const chartOptions = {
  responsive: true,
  maintainAspectRatio: false,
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
      ticks: { color: "#111827", font: { size: 11, weight: "600" } },
    },
    y: {
      border: { display: false },
      grid: { color: "#F3F4F6" },
      ticks: { color: "#6B7280", font: { size: 11 } },
    },
  },
};
</script>

<template>
  <div class="chart-box">
    <Bar :data="chartData" :options="chartOptions" />
  </div>
</template>

<style scoped>
.chart-box {
  position: relative;
  height: 295px;
  width: 100%;
}
</style>
