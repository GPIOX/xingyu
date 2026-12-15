// Single-color line art at a common 24px grid.
const paths = {
  key: '<circle cx="8" cy="15" r="5.3"/><path d="M11.8 11.2 20.5 2.5M16.2 6.8l2.8 2.8m-.4-5.1 2.9 2.9"/>',
  eye: '<path d="M2 12s3.8-7 10-7 10 7 10 7-3.8 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
  eyeOff:
    '<path d="m3 3 18 18M9.5 5.4A11 11 0 0 1 12 5c6.2 0 10 7 10 7a18 18 0 0 1-3.1 3.9M5.6 7.4A17 17 0 0 0 2 12s3.8 7 10 7a11 11 0 0 0 4.4-1M10 10a3 3 0 0 0 4 4"/>',
  shine:
    '<path d="M12 1.5C13.5 9.8 14.1 10.6 22.5 12 14.1 13.4 13.5 14.2 12 22.5 10.5 14.2 9.9 13.4 1.5 12 9.9 10.6 10.5 9.8 12 1.5Z" fill="currentColor" stroke="none"/>',
  sparkles:
    '<path d="M10 3C11.2 9.8 12.3 11 19 12.3c-6.7 1.3-7.8 2.4-9 9.2-1.2-6.8-2.3-7.9-9-9.2C7.7 11 8.8 9.8 10 3Z"/><path d="M19 1.5v6m3-3h-6M20 17v4m2-2h-4"/>',
  match:
    '<path d="M11 19.5C7 16.9 1.5 12.9 1.5 8.1c0-4.3 5.1-5.9 7.8-2.5 2.8-3.5 7.9-1.6 7.9 2.7"/><path d="M16.4 20.5c-2.1-1.4-6.3-4.5-6.3-7.4 0-3.3 4-4.8 6.3-1.9 2.3-2.9 6.1-1.4 6.1 1.9 0 2.9-4.1 6-6.1 7.4Z"/>',
  book: '<path d="M12 6C9.4 4 5.5 3.6 2 4v15c3.5-.4 7.4 0 10 2 2.6-2 6.5-2.4 10-2V4c-3.5-.4-7.4 0-10 2Zm0 0v15"/><path d="m6.9 8 .7 2.1 1.9.9-1.9.6-.7 2.2-.6-2.2-1.9-.6 1.9-.9Z" fill="currentColor" stroke="none"/>',
  history: '<path d="M3 5v5h5M3.1 10a9.1 9.1 0 1 1 1.5 7.6"/><path d="M12 6.8v5.5l3.6 2.1"/>',
  settings:
    '<path d="m9.6 2-.5 2.4-2 .98-2.3-.85-2.4 4.1L4.3 10v3.4L2.5 15l2.4 4 2.4-.73 2 1.15.5 2.3h4.55l.5-2.3 2-1.15 2.25.73 2.4-4-1.83-1.6V10l1.84-1.45-2.4-4.02-2.23.85-2-.98L14.35 2Z"/><circle cx="12" cy="12" r="3.4"/>',
  left: '<path d="m15 5-7 7 7 7"/>',
  right: '<path d="m9 5 7 7-7 7"/>',
  down: '<path d="m5 9 7 7 7-7"/>',
  back: '<path d="M20.5 12h-17m7-7-7 7 7 7"/>',
  save: '<path d="M6 3h12a1 1 0 0 1 1 1v17l-7-4.5L5 21V4a1 1 0 0 1 1-1Z"/>',
  sun: '<circle cx="12" cy="12" r="4.6"/><path d="M12 1v3m0 16v3M1 12h3m16 0h3M4.2 4.2l2.2 2.2m11.2 11.2 2.2 2.2M4.2 19.8l2.2-2.2M17.6 6.4l2.2-2.2"/>',
  moon: '<path d="M20.7 15.5A9.2 9.2 0 0 1 8.4 3.2a9.3 9.3 0 1 0 12.3 12.3Z"/><path d="m16 2.2 1.2 3.6L21 7l-3.8 1.2L16 12l-1.2-3.8L11 7l3.8-1.2Z" fill="currentColor" stroke="none"/>',
  calendar:
    '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18M7 14h1m3.5 0h1m3.5 0h1M7 17.5h1m3.5 0h1"/>',
  planet:
    '<circle cx="12" cy="12" r="7.5"/><path d="M4.6 11.5C2 13.4.5 15.5 1.1 16.7c.9 1.9 6.6 1.1 12.4-1.8 6-3 10.3-6.7 9.4-8.5-.5-1.15-2.6-1.3-5.5-.8"/>',
  heart:
    '<path d="M12 21S2 14.6 2 8.5c0-5.3 6.3-7.4 10-2.6 3.7-4.8 10-2.7 10 2.6C22 14.6 12 21 12 21Z"/>',
  case: '<rect x="2" y="7" width="20" height="14" rx="2"/><path d="M8 7V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v3M2 12q10 5 20 0M12 13v3"/>',
  coin: '<circle cx="12" cy="12" r="9.5"/><path d="m8.5 7 3.5 5 3.5-5M8.5 12h7m-7 3h7m-3.5-3v5"/>',
  chat: '<path d="M21.5 11a9.5 9 0 0 1-13 8.6L3 21l1.3-5a9.6 9 0 1 1 17.2-5Z"/><path d="M7.5 10H16m-8.5 4h5.2"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  send: '<path d="M12 20V4m-7 7 7-7 7 7"/>',
  trash:
    '<path d="M3 6h18M9 6V3h6v3m4 0-.9 14a1.2 1.2 0 0 1-1.2 1H7.1a1.2 1.2 0 0 1-1.2-1L5 6m5 4v7m4-7v7"/>',
  search: '<circle cx="10.5" cy="10.5" r="7.3"/><path d="m16 16 5.3 5.3"/>',
  check: '<path d="m4.3 12 5.1 5.2 10.3-10.4"/>',
  swap: '<path d="m16 3 4.5 4.5L16 12M4 7.5h16.5M8 21l-4.5-4.5L8 12m12 4.5H3.5"/>',
  pin: '<path d="m12 2 2.8 6.5 7 .6-5.3 4.6 1.6 7L12 17l-6.1 3.7 1.6-7-5.3-4.6 7-.6Z"/>',
  copy: '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 5V4a1 1 0 0 0-1-1H4a1 1 0 0 0-1 1v11a1 1 0 0 0 1 1h1"/>',
  info: '<circle cx="12" cy="12" r="9.5"/><path d="M12 16.8v-5.5M12 7v.7"/>',
  lock: '<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M7 10V7a5 5 0 1 1 10 0v3m-5 4v3"/>',
}
export const icon = (name, size = 20) =>
  '<svg class="ico ico-' +
  name +
  '" width="' +
  size +
  '" height="' +
  size +
  '" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">' +
  (paths[name] || paths.shine) +
  '</svg>'

// A single left ornament, mirrored in CSS, gives the page title a compass-like axis.
export const flourish =
  '<svg class="flourish" aria-hidden="true" width="111" height="40" viewBox="0 0 111 40" fill="none"><path stroke="currentColor" stroke-width=".8" d="M4 20h82m9 0h14"/><path fill="currentColor" d="m90 2 2.4 13.8L106 20l-13.6 3.6L90 38l-2.8-14.4L74 20l13.2-4.2Z"/><path d="m39 20 3-3 3 3-3 3Z" fill="currentColor"/><circle cx="3" cy="20" r="1.5" fill="currentColor"/><circle cx="65" cy="20" r="1.6" fill="currentColor"/><path d="m77 7 .8 3.2L81 11l-3.2.8L77 15l-.8-3.2L73 11l3.2-.8Z" fill="currentColor"/></svg>'
