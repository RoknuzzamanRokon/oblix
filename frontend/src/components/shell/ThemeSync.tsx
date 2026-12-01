"use client";

import { useLayoutEffect } from "react";

import { applyTheme, savedTheme } from "@/lib/theme";

/**
 * Applies the saved theme after hydration. The <head> script already did it before the
 * first paint; this puts it back where React resets <html> (Strict Mode's dev remount)
 * and keeps the browser's theme-color in step.
 */
export function ThemeSync() {
  useLayoutEffect(() => {
    applyTheme(savedTheme());
  }, []);
  return null;
}
