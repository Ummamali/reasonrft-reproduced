export const LABEL = { pro: "Promising", neu: "Neutral", unp: "Unpromising", idea: "Untested", base: "Baseline" };
export const LEGEND = [["pro", "Promising: iterate on it"], ["neu", "Neutral: explore more"], ["unp", "Unpromising: negative results"],
  ["idea", "Untested: idea only, no results yet"], ["base", "Baseline"]];
// size of the task in units (questions, images...)
export const totalOf = task => task.total;
export const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
// +1.2 / −1.2 / 0.0
export const signed = d => (d > 0 ? "+" : d < 0 ? "−" : "") + Math.abs(d).toFixed(1);
