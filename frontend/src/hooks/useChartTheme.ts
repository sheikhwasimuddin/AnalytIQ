import { useTheme } from "../context/ThemeContext";

export interface ChartTheme {
  isDark: boolean;
  primary: string;
  secondary: string;
  amber: string;
  rose: string;
  grid: string;
  axis: string;
  barStroke: string;
  palette: string[];
  tickStyle: { fontSize: number; fontFamily: string; fill: string };
  tooltipStyle: React.CSSProperties;
  legendStyle: React.CSSProperties;
}

/**
 * Reactive chart colors & styles so ink-black lines, bars, axes, and tooltips
 * automatically invert to high-contrast paper-white in Dark ("INK") mode.
 */
export function useChartTheme(): ChartTheme {
  const { theme } = useTheme();
  const isDark = theme === "dark";

  return {
    isDark,
    primary: isDark ? "#3B78FF" : "#004CFF",
    secondary: isDark ? "#F7F8FA" : "#101114",
    amber: isDark ? "#FBBF24" : "#D97706",
    rose: isDark ? "#FB7185" : "#E11D48",
    grid: isDark ? "#2A2E38" : "#DDE1E8",
    axis: isDark ? "#CBD5E1" : "#101114",
    barStroke: isDark ? "#F7F8FA" : "#101114",
    palette: isDark
      ? ["#3B78FF", "#F7F8FA", "#10B981", "#FBBF24", "#FB7185", "#94A3B8", "#38BDF8", "#A78BFA"]
      : ["#004CFF", "#101114", "#059669", "#D97706", "#E11D48", "#4F628E", "#0284C7", "#64748B"],
    tickStyle: {
      fontSize: 10,
      fontFamily: "JetBrains Mono",
      fill: isDark ? "#E2E8F0" : "#101114",
    },
    tooltipStyle: {
      borderRadius: 0,
      border: isDark ? "2px solid #F7F8FA" : "2px solid #101114",
      boxShadow: isDark ? "3px 3px 0px #3B78FF" : "3px 3px 0px #004CFF",
      backgroundColor: isDark ? "#0C0D10" : "#FFFFFF",
      color: isDark ? "#F7F8FA" : "#101114",
      fontFamily: "JetBrains Mono, monospace",
      fontSize: 11,
    },
    legendStyle: {
      fontSize: 11,
      fontFamily: "JetBrains Mono",
      color: isDark ? "#F7F8FA" : "#101114",
    },
  };
}
