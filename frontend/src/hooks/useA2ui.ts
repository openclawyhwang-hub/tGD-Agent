/**
 * React hook for A2UI integration.
 * Wraps @a2ui/web_core's MessageProcessor with React state management.
 */
"use client";

import { useEffect, useRef, useState, useCallback } from "react";

// A2UI v0.9 message types (from the protocol spec)
export interface A2uiMessage {
  version: "v0.9";
  createSurface?: {
    surfaceId: string;
    catalogId?: string;
    theme?: Record<string, unknown>;
    sendDataModel?: boolean;
  };
  updateComponents?: {
    surfaceId: string;
    components: unknown[];
    /** When true, replaces all components instead of appending */
    replace?: boolean;
  };
  updateDataModel?: {
    surfaceId: string;
    data: Record<string, unknown>;
  };
  surfaceEvent?: {
    surfaceId: string;
    eventName: string;
    payload?: unknown;
  };
  [key: string]: unknown;
}

export interface A2uiSurface {
  id: string;
  processor: any;
}

/**
 * Hook that provides A2UI message processing and surface management.
 *
 * Usage:
 *   const { surfaces, processMessages, getSurface } = useA2ui();
 *   // When A2UI messages arrive from the backend:
 *   processMessages(a2uiMessages);
 *   // Then render: <A2uiRenderer surface={getSurface('main-chat')} />
 */
export function useA2ui() {
  const processorRef = useRef<any>(null);
  const [surfaces, setSurfaces] = useState<Map<string, any>>(new Map());

  // Initialize MessageProcessor once
  useEffect(() => {
    let mounted = true;

    import("@a2ui/web_core/v0_9").then(({ MessageProcessor }) => {
      if (!mounted) return;

      // Import basic catalog from @a2ui/lit
      import("@a2ui/lit/v0_9").then(({ basicCatalog }) => {
        if (!mounted) return;

        const processor = new MessageProcessor([basicCatalog]);

        processor.onSurfaceCreated((surface: any) => {
          setSurfaces((prev) => {
            const next = new Map(prev);
            next.set(surface.id, surface);
            return next;
          });
        });

        processor.onSurfaceDeleted((surfaceId: string) => {
          setSurfaces((prev) => {
            const next = new Map(prev);
            next.delete(surfaceId);
            return next;
          });
        });

        processorRef.current = processor;
      });
    });

    return () => {
      mounted = false;
    };
  }, []);

  const processMessages = useCallback((messages: A2uiMessage[]) => {
    if (!processorRef.current) return;
    try {
      processorRef.current.processMessages(messages);
    } catch (err) {
      console.error("[A2UI] processMessages error:", err);
    }
  }, []);

  const getSurface = useCallback(
    (id: string) => surfaces.get(id) || null,
    [surfaces]
  );

  return { surfaces, processMessages, getSurface };
}
