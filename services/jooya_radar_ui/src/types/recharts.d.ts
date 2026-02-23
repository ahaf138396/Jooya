import type { ComponentType } from "react";

declare module "recharts" {
  // Minimal module declaration to satisfy TypeScript when using Recharts in this UI bundle.
  export const ResponsiveContainer: ComponentType<any>;
  export const BarChart: ComponentType<any>;
  export const Bar: ComponentType<any>;
  export const CartesianGrid: ComponentType<any>;
  export const XAxis: ComponentType<any>;
  export const YAxis: ComponentType<any>;
  export const Tooltip: ComponentType<any>;
}
