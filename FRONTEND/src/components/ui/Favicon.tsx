import { useState } from "react";
import { Globe } from "lucide-react";

// Domain favicon with a graceful fallback. Google's s2 endpoint is used rather
// than hitting each origin directly: it normalises size and never 404s into a
// broken-image icon.
export default function Favicon({ domain, size = 14 }: { domain: string; size?: number }) {
  const [failed, setFailed] = useState(false);

  if (!domain || failed) {
    return <Globe size={size} className="shrink-0 text-ink-muted" aria-hidden />;
  }
  return (
    <img
      src={`https://www.google.com/s2/favicons?domain=${encodeURIComponent(domain)}&sz=32`}
      alt=""
      width={size}
      height={size}
      loading="lazy"
      onError={() => setFailed(true)}
      className="shrink-0 rounded-sm"
      style={{ width: size, height: size }}
    />
  );
}
