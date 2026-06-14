/**
 * React wrapper for the A2UI Lit <a2ui-surface> web component.
 * Usage: <A2uiRenderer surface={surface} />
 */
"use client";

import { useEffect, useRef, createElement } from "react";

interface A2uiRendererProps {
  surface: any;
  className?: string;
}

/**
 * Renders an A2UI surface inside React.
 * The Lit <a2ui-surface> web component is mounted via a ref,
 * and the surface object is passed as a property.
 */
export function A2uiRenderer({ surface, className }: A2uiRendererProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const elementRef = useRef<any>(null);

  useEffect(() => {
    if (!containerRef.current || !surface) return;

    // Clean up previous element
    if (elementRef.current) {
      elementRef.current.remove();
      elementRef.current = null;
    }

    // Create the Lit web component
    const el = document.createElement("a2ui-surface") as any;
    el.surface = surface;
    el.style.width = "100%";
    el.style.minHeight = "100px";
    containerRef.current.appendChild(el);
    elementRef.current = el;

    return () => {
      if (elementRef.current) {
        elementRef.current.remove();
        elementRef.current = null;
      }
    };
  }, [surface]);

  // Update surface when it changes
  useEffect(() => {
    if (elementRef.current && surface) {
      elementRef.current.surface = surface;
    }
  }, [surface]);

  if (!surface) {
    return createElement("div", { className }, "⏳ Loading A2UI surface…");
  }

  return createElement("div", {
    ref: containerRef,
    className: className || "a2ui-container",
    style: { width: "100%" },
  });
}
