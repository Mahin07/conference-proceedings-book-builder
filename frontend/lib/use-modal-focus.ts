"use client";

import { useEffect, useRef } from "react";

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * Keyboard behaviour for modal dialogs (WAI-ARIA dialog pattern), for pages that render their
 * dialogs as `role="dialog" aria-modal="true"`:
 * - when a dialog opens, focus moves into it (first field or button);
 * - Tab and Shift+Tab stay inside the open dialog;
 * - when it closes, focus returns to the control that opened it.
 * Escape handling stays with each page, which knows whether closing is allowed right now.
 */
export function useModalFocus(open: boolean): void {
  const returnTo = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return;
    returnTo.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const currentDialog = () => {
      const dialogs = document.querySelectorAll<HTMLElement>('[role="dialog"][aria-modal="true"]');
      return dialogs[dialogs.length - 1] ?? null;
    };
    const focusables = (dialog: HTMLElement) =>
      [...dialog.querySelectorAll<HTMLElement>(FOCUSABLE)].filter((element) => element.offsetParent !== null || element === document.activeElement);

    const frame = window.requestAnimationFrame(() => {
      const dialog = currentDialog();
      if (!dialog || dialog.contains(document.activeElement)) return;
      const first = focusables(dialog)[0];
      if (first) first.focus();
      else {
        dialog.tabIndex = -1;
        dialog.focus();
      }
    });

    const trap = (event: KeyboardEvent) => {
      if (event.key !== "Tab") return;
      const dialog = currentDialog();
      if (!dialog) return;
      const items = focusables(dialog);
      if (!items.length) {
        event.preventDefault();
        return;
      }
      const first = items[0];
      const last = items[items.length - 1];
      const active = document.activeElement;
      if (event.shiftKey && (active === first || !dialog.contains(active))) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && (active === last || !dialog.contains(active))) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", trap);
    return () => {
      window.cancelAnimationFrame(frame);
      document.removeEventListener("keydown", trap);
      const target = returnTo.current;
      // Return focus after the dialog has been removed from the page.
      window.requestAnimationFrame(() => {
        if (target && document.contains(target)) target.focus();
      });
    };
  }, [open]);
}
