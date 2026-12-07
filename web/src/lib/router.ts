import { useEffect, useState } from "react";

// Tiny hash router: #/jobs, #/jobs/<id>, #/tracker ... (no server routes needed, works from any path)
export function useRoute(): [string[], (to: string) => void] {
  const read = () => (window.location.hash.replace(/^#\/?/, "") || "jobs").split("/").map(decodeURIComponent);
  const [parts, setParts] = useState<string[]>(read);
  useEffect(() => {
    const on = () => setParts(read());
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return [parts, (to: string) => { window.location.hash = `#/${to}`; }];
}
