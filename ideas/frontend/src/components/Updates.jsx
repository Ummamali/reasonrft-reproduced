import { useEffect, useState } from "react";
import { getVersion } from "../api.js";

// Checks every few seconds whether the data files changed (e.g. an agent recorded a result) and offers a reload.
const EVERY = 5000;

export default function Updates() {
  const [changed, setChanged] = useState(false);
  useEffect(() => {
    let first = null, timer;
    const check = () => getVersion().then(v => {
      if (first === null) first = v;
      else if (v !== first) { setChanged(true); return; }
      timer = setTimeout(check, EVERY);
    }, () => { timer = setTimeout(check, EVERY * 3); });
    check();
    return () => clearTimeout(timer);
  }, []);
  if (!changed) return null;
  return (
    <div className="panel updates" role="status">
      The data has changed since this page was loaded.
      <button className="btn" onClick={() => location.reload()}>Reload</button>
    </div>
  );
}
