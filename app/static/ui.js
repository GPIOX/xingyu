import { icon, flourish } from './icons.js'
export { icon }
export const $ = (selector, root = document) => root.querySelector(selector)
export const escape = (s = '') =>
  String(s ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  )
export const imageFor = (sign, cls = '') => {
  const size =
    cls === 'cover'
      ? '(max-width:710px) 150px, 280px'
      : cls === 'pair-art'
        ? '(max-width:520px) 160px, 212px'
        : cls === 'card-art'
          ? '(max-width:520px) 120px, 174px'
          : '96px'
  return `<img class="${cls}" src="/static/art/${sign}.webp" srcset="/static/art/sm/${sign}.webp 192w, /static/art/md/${sign}.webp 384w, /static/art/${sign}.webp 768w" sizes="${size}" alt="" decoding="async">`
}
export const heading = (text) =>
  `<h1 class="ornate-title">${flourish}<span>${escape(text)}</span>${flourish}</h1>`
export const label = (s) => `<span class="small-label">${icon('shine', 11)}${escape(s)}</span>`
export const empty = (title, description, extra = '') =>
  `<section class="empty glass"><img width="62" height="62" alt="" src="/static/mark.svg"><h2>${escape(title)}</h2><p>${escape(description)}</p>${extra}</section>`
export const state = {
  today: '',
  day: '',
  period: 'day',
  signs: [],
  settings: null,
  view: null,
  current: null,
  pair: [
    { sign: 'leo', gender: 'female' },
    { sign: 'libra', gender: 'male' },
  ],
  history: { kind: '', q: '', favorite: false, offset: 0 },
  pending: new Map(),
  drafts: new Map(),
  errors: new Map(),
}
export const byId = (id) => state.signs.find((s) => s.id === id)
export const activeService = () => state.settings.choices.find((p) => p.id === state.settings.provider)
export const siteNav = [
  ['home', '星座运势', 'sparkles', '#/'],
  ['match', '星座配对', 'match', '#/match'],
  ['atlas', '星座图鉴', 'book', '#/atlas'],
]
export const kindPaths = { horoscope: 'home', compatibility: 'match', personality: 'atlas' }
export const kindNames = {
  horoscope: '星座运势',
  compatibility: '星座配对',
  personality: '星座图鉴',
  history: '占卜记录',
}

export async function request(path, method = 'GET', body) {
  const args = { method, redirect: 'error', cache: 'no-store', headers: { Accept: 'application/json' } }
  if (method !== 'GET') {
    args.headers['Content-Type'] = 'application/json'
    args.body = JSON.stringify(body ?? {})
  }
  let resp
  try {
    resp = await fetch('/api' + path, args)
  } catch {
    throw new Error('无法连接本机服务，请确认星屿正在运行。')
  }
  const json = await resp.json().catch(() => null)
  if (!resp.ok || !json) {
    const error = new Error(
      typeof json?.detail === 'string' ? json.detail : '暂时无法打开，请稍后再试。',
    )
    error.status = resp.status
    throw error
  }
  return json
}
let toastTimer
export function toast(message) {
  const el = $('#toast')
  el.textContent = message
  el.classList.add('show')
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => el.classList.remove('show'), 3200)
}
export function modal(title, contents, style = '') {
  const el = $('#modal')
  el.className = style
  el.innerHTML = `<div class="modal-content"><header><h2 id="modal-title">${escape(title)}</h2><button class="icon-button" aria-label="关闭" data-action="close">${icon('close', 22)}</button></header>${contents}</div>`
  if (!el.open) el.showModal()
  el.scrollTop = 0
  return el
}
export const hideModal = () => $('#modal').close()
export const pad = (n) => String(n).padStart(2, '0')
export function utcDate(day) {
  return new Date(day + 'T00:00:00Z')
}
export const dayString = (date) => date.toISOString().slice(0, 10)
export function move(day, amount, period) {
  const t = utcDate(day)
  if (period === 'month') {
    const target = t.getUTCMonth() + amount,
      d = t.getUTCDate()
    t.setUTCDate(1)
    t.setUTCMonth(target)
    t.setUTCDate(
      Math.min(d, new Date(Date.UTC(t.getUTCFullYear(), t.getUTCMonth() + 1, 0)).getUTCDate()),
    )
  } else t.setUTCDate(t.getUTCDate() + amount * (period === 'week' ? 7 : 1))
  const shifted = dayString(t)
  if (period === 'week' && !validDay(shifted)) {
    // A partial first/last week can overlap the selectable year range even
    // if the weekday the reader started on is outside that range.
    const edge = shifted < '2000-01-01' ? '2000-01-01' : '2099-12-31'
    if (dateText(shifted, 'week') === dateText(edge, 'week')) return edge
  }
  return shifted
}
export function dateText(day, period) {
  const t = utcDate(day)
  const md = (d) => `${d.getUTCMonth() + 1}月${d.getUTCDate()}日`
  if (period === 'month') return `${t.getUTCFullYear()}年${t.getUTCMonth() + 1}月`
  if (period === 'week') {
    const first = utcDate(move(day, -((t.getUTCDay() + 6) % 7), 'day'))
    const last = utcDate(move(dayString(first), 6, 'day'))
    const sy = first.getUTCFullYear(),
      ey = last.getUTCFullYear()
    return `${sy}年${md(first)} – ${sy === ey ? '' : ey + '年'}${md(last)}`
  }
  return `${t.getUTCFullYear()}年${md(t)}  ·  星期${'日一二三四五六'[t.getUTCDay()]}`
}
export const validDay = (d) => d >= '2000-01-01' && d <= '2099-12-31'
export function birthdaySign(m, d) {
  const stamp = pad(m) + '.' + pad(d)
  return state.signs.find((s) =>
    s.start < s.end ? stamp >= s.start && stamp <= s.end : stamp >= s.start || stamp <= s.end,
  )
}

export function drawStars() {
  const canvas = $('#stars')
  const w = window.innerWidth,
    h = Math.max(1150, window.innerHeight),
    dpi = Math.min(2, devicePixelRatio || 1)
  canvas.width = Math.round(w * dpi)
  canvas.height = Math.round(h * dpi)
  const ctx = canvas.getContext('2d')
  ctx.scale(dpi, dpi)
  let seed = 30589
  const random = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646
  for (let i = 0; i < (w * h) / 2450; i++) {
    const x = random() * w,
      y = random() * h,
      d = random()
    const r = d > 0.983 ? 1.25 : random() * 0.72 + 0.18
    ctx.fillStyle = random() > 0.8 ? '#fbe1b3' : '#dad5ff'
    ctx.globalAlpha = 0.17 + random() * (y < 340 ? 0.66 : 0.39)
    if (d > 0.983) {
      ctx.beginPath()
      ctx.moveTo(x - 3.6, y)
      ctx.quadraticCurveTo(x, y - 0.4, x, y - 5)
      ctx.quadraticCurveTo(x, y - 0.4, x + 3.6, y)
      ctx.quadraticCurveTo(x, y + 0.4, x, y + 5)
      ctx.quadraticCurveTo(x, y + 0.4, x - 3.6, y)
      ctx.fill()
    }
    ctx.beginPath()
    ctx.arc(x, y, r, 0, 2 * Math.PI)
    ctx.fill()
  }
}
