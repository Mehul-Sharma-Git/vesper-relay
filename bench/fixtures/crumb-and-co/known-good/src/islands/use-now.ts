// The visitor's clock for the status and today islands: null in the server render and on the first
// client render (so hydration matches the HTML), then the current instant, refreshed every 60 s.
import { useEffect, useState } from "react";

import { REFRESH_MS } from "./opening";

export function useNow(): Date | null {
  const [now, setNow] = useState<Date | null>(null);
  useEffect(() => {
    setNow(new Date());
    const timer = window.setInterval(() => setNow(new Date()), REFRESH_MS);
    return () => window.clearInterval(timer);
  }, []);
  return now;
}
