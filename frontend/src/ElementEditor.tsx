export type Element = {
  id: string; type: string; x: number; y: number; width: number; height: number;
  font_family?: 'sans-serif' | 'serif' | 'monospace'; font_weight?: 400 | 700; line_height?: number; text_align?: 'left' | 'center' | 'right'; wrap?: boolean; src?: string; text?: string; color?: string; background?: string; border?: string;
  parent_id?: string | null; radius?: number; border_width?: number; font_size?: number; geometry?: string;
  /** Text shown inside an empty input. */
  placeholder?: string;
  /** How sure the detector was about this element, 0-1. Below 0.7 it is queued for review. */
  confidence?: number;
};
export type Layout = { responsive?: boolean; version: number; background: string; viewport: { width: number; height: number }; elements: Element[]; limitations: string[] };
