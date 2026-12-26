// Fitted parameters are prepended after the last round. No label or ranking lookup.
function predict(design) {
  const parts = design.split("|");
  const group = parts.length === 2 ? parts[0] : "alloy";
  const input = Object.fromEntries([...parts.at(-1).matchAll(/([A-Z][a-z]?)([0-9.]+)/g)]
    .map(m => [m[1], Number(m[2])]));
  const model = models[group];
  const columns = group === "alloy" ? ["Co", "Fe", "Ni"] : group.split("-");
  const x = columns.map((key, i) => {
    const [low, span] = model.ranges[i];
    return span ? ((input[key] || 0) - low) / span : 0;
  });
  let result = model.center;
  model.points.forEach((point, j) => {
    const d = model.rate * Math.hypot(...point.map((v, i) => v - x[i]));
    result += model.weights[j] * (1 + d) * Math.exp(-d);
  });
  return (result - model.offset) / model.divisor;
}
