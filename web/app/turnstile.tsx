"use client";

// Cloudflare Turnstile bot check. The API verifies each token server-side; tokens are single-use
// and expire after 5 minutes, so the widget is reset after every question.
// Off when NEXT_PUBLIC_TURNSTILE_SITE_KEY is unset (local dev).

import Script from "next/script";
import { useEffect, useRef, type RefObject } from "react";

type TurnstileApi = {
  render: (container: string, options: Record<string, unknown>) => string;
  reset: (widgetId: string) => void;
  remove: (widgetId: string) => void;
};

declare global {
  interface Window {
    turnstile?: TurnstileApi;
  }
}

export const TURNSTILE_SITE_KEY = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY ?? "";
const CONTAINER_ID = "turnstile-widget";

/** Ask for a fresh token (after one has been used or has expired). */
export function resetTurnstile(widgetRef: RefObject<string | null>) {
  if (widgetRef.current && window.turnstile) window.turnstile.reset(widgetRef.current);
}

export default function Turnstile({
  onToken,
  widgetRef,
}: {
  onToken: (token: string | null) => void;
  widgetRef: RefObject<string | null>;
}) {
  const onTokenRef = useRef(onToken);
  useEffect(() => {
    onTokenRef.current = onToken;
  }, [onToken]);

  useEffect(() => () => {
    // Clean up on unmount (e.g. navigating to /about) so it re-renders cleanly on return.
    if (widgetRef.current && window.turnstile) window.turnstile.remove(widgetRef.current);
    widgetRef.current = null;
  }, [widgetRef]);

  if (!TURNSTILE_SITE_KEY) return null;
  return (
    <>
      <Script
        src="https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit"
        onReady={() => {
          if (!window.turnstile || widgetRef.current) return;
          widgetRef.current = window.turnstile.render(`#${CONTAINER_ID}`, {
            sitekey: TURNSTILE_SITE_KEY,
            action: "ask", // the API rejects tokens issued for any other action
            theme: "auto",
            size: "flexible",
            callback: (token: string) => onTokenRef.current(token),
            "error-callback": () => onTokenRef.current(null),
            "expired-callback": () => onTokenRef.current(null),
          });
        }}
      />
      <div id={CONTAINER_ID} />
    </>
  );
}
