export const FONT_FAMILIES = ['sans-serif', 'serif', 'monospace', 'Inter', 'Roboto', 'Open Sans', 'Montserrat', 'Poppins', 'Lato'] as const;
export type FontFamily = typeof FONT_FAMILIES[number];
export const FONT_WEIGHTS = [400, 500, 600, 700] as const;
export type FontWeight = typeof FONT_WEIGHTS[number];
export type Element = {
  id: string; type: string; x: number; y: number; width: number; height: number;
  font_family?: FontFamily; font_weight?: FontWeight; line_height?: number; text_align?: 'left' | 'center' | 'right'; wrap?: boolean; src?: string; text?: string; color?: string; background?: string; border?: string;
  parent_id?: string | null; radius?: number; border_width?: number; font_size?: number; geometry?: string;
  /** Text shown inside an empty input. */
  placeholder?: string;
  /** How sure the detector was about this element, 0-1. Below 0.7 it is queued for review. */
  confidence?: number;
};
export type Layout = { responsive?: boolean; version: number; background: string; viewport: { width: number; height: number }; elements: Element[]; limitations: string[] };
