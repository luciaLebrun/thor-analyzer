// Apply the saved theme before first paint (no flash). Kept separate because the CSP forbids inline scripts.
try {
  const t = localStorage.getItem("thor.theme");
  if (t === "light" || t === "dark") document.documentElement.dataset.theme = t;
} catch (e) { /* storage unavailable: follow the OS */ }
