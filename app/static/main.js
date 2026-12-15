import {
  $,
  state,
  icon,
  siteNav,
  kindPaths,
  escape as esc,
  request,
  toast,
  modal,
  hideModal,
  drawStars,
  move,
  validDay,
  birthdaySign,
  empty,
} from './ui.js'
import {
  grid,
  periodBlock,
  matchPage,
  chooseDialog,
  birthdayDialog,
  renderBirthday,
  dateDialog,
  aboutDialog,
  historyPage,
  renderHistory,
} from './views.js'
import { readingPage, openSettings, ask, showAI, copyText } from './reading.js'

const main = $('#main')
const appModal = $('#modal')
let routeSerial = 0,
  historySerial = 0,
  searchTimeout,
  opening = false

function setNav(page) {
  for (const link of document.querySelectorAll('#nav a,#records-link')) {
    if (link.dataset.view === page) link.setAttribute('aria-current', 'page')
    else link.removeAttribute('aria-current')
  }
}
function screen() {
  const [name, key] = location.hash.replace(/^#\/?/, '').split('?')[0].split('/')
  return [name || 'home', key]
}
function remember() {
  window.history.replaceState(
    { day: state.day, today: state.today, period: state.period, pair: state.pair },
    '',
  )
}
function loadSelection() {
  const saved = history.state
  if (!saved) return
  if (saved.day && validDay(saved.day))
    state.day = screen()[0] !== 'reading' && saved.day === saved.today ? state.today : saved.day
  if (['day', 'week', 'month'].includes(saved.period)) state.period = saved.period
  if (saved.pair?.length === 2) state.pair = saved.pair
}
async function route() {
  const seq = ++routeSerial
  historySerial++
  clearTimeout(searchTimeout)
  hideModal()
  loadSelection()
  let [view, id] = screen()
  if (!['home', 'match', 'atlas', 'history', 'reading'].includes(view)) view = 'home'
  state.view = view
  if (view !== 'reading') state.current = null
  const title = {
    home: '星座运势',
    match: '星座配对',
    atlas: '星座图鉴',
    history: '占卜记录',
    reading: '星座解读',
  }
  document.title = title[view] + ' · 星屿 ASTRIA'
  document.body.dataset.view = view
  setNav(view)
  window.scrollTo(0, 0)
  if (view === 'home' || view === 'atlas') main.innerHTML = grid(view === 'atlas')
  if (view === 'match') main.innerHTML = matchPage()
  if (view === 'history') {
    main.innerHTML = historyPage()
    await loadHistory()
  }
  if (view === 'reading') {
    if (!/^[a-f0-9]{32}$/.test(id || '')) {
      location.replace('#/')
      return
    }
    if (state.current?.id !== id)
      main.innerHTML = '<div class="loading" role="status">正在读取星笺…</div>'
    try {
      const alreadySelected = state.current?.id === id
      const row = alreadySelected ? state.current : await request('/readings/' + id)
      if (routeSerial !== seq) return
      state.current = row
      if (row.spec.kind === 'horoscope' && !alreadySelected && !history.state?.day) {
        state.period = row.spec.period
        state.day = row.spec.date
      } else if (row.spec.kind === 'compatibility') {
        state.pair = [
          { sign: row.spec.sign, gender: row.spec.gender },
          { sign: row.spec.partner, gender: row.spec.partner_gender },
        ]
      }
      setNav(kindPaths[row.kind])
      document.title = row.title + ' · 星屿'
      main.innerHTML = readingPage(row)
    } catch (e) {
      if (routeSerial === seq)
        main.innerHTML = empty(
          '记录暂时无法打开',
          e.message,
          '<a class="secondary" href="#/history">返回记录</a>',
        )
    }
  }
  if (routeSerial === seq) {
    remember()
    main.focus({ preventScroll: true })
  }
}

async function openReading(spec) {
  if (opening) return
  const seq = routeSerial
  opening = true
  main.setAttribute('aria-busy', 'true')
  try {
    const row = await request('/readings', 'POST', spec)
    if (routeSerial !== seq) return
    remember()
    const prior = state.current
    state.current = row
    if (spec.kind === 'horoscope') {
      state.day = spec.date
      state.period = spec.period
    }
    if (prior?.id === row.id) {
      remember()
      await route()
      return
    }
    const fromHistory = location.hash.endsWith('?from=history')
    location.hash = '#/reading/' + row.id + (fromHistory ? '?from=history' : '')
  } catch (e) {
    toast(e.message)
  } finally {
    main.removeAttribute('aria-busy')
    opening = false
  }
}
function signReading(sign, kind = state.view === 'atlas' ? 'personality' : 'horoscope') {
  return openReading(
    kind === 'horoscope' ? { sign, kind, period: state.period, date: state.day } : { sign, kind },
  )
}

async function loadHistory() {
  const list = $('#archive-list')
  if (!list) return
  const seq = ++historySerial
  const params = new URLSearchParams(
    Object.entries(state.history).filter(([, v]) => v !== '' && v !== false),
  )
  list.setAttribute('aria-busy', 'true')
  try {
    const result = await request('/history?' + params)
    if (seq !== historySerial) return
    if (!result.items.length && state.history.offset > 0) {
      state.history.offset = Math.max(0, state.history.offset - 15)
      return loadHistory()
    }
    list.innerHTML = renderHistory(result)
  } catch (e) {
    if (seq === historySerial)
      list.innerHTML = empty(
        '无法读取记录',
        e.message,
        '<button class="secondary" data-action="retry">重试</button>',
      )
  } finally {
    if (seq === historySerial) list.removeAttribute('aria-busy')
  }
}
async function favorite(btn) {
  const id = btn.dataset.save,
    star = btn.getAttribute('aria-pressed') !== 'true'
  btn.disabled = true
  try {
    await request('/readings/' + id + '/favorite', 'PUT', { favorite: star })
    if (state.current?.id === id) {
      state.current.favorite = star
      btn.innerHTML = icon('save', 17) + (star ? '已收藏' : '收藏')
      btn.setAttribute('aria-pressed', String(star))
    }
    if (state.view === 'history') await loadHistory()
    toast(star ? '已加入收藏' : '已取消收藏')
  } catch (e) {
    toast(e.message)
  } finally {
    btn.disabled = false
  }
}
function confirmDelete(btn) {
  const name = btn.closest('.history-row').querySelector('h3').textContent
  const id = btn.dataset.delete
  modal(
    '删除这份记录？',
    `<p>「${esc(name)}」的解读和所有追问都会从本机删除，删除后无法恢复。</p>
    <div class="actions"><button class="secondary" data-action="close">取消</button><button class="danger" id="delete-confirm">确认删除</button></div>`,
    'compact',
  )
  $('#delete-confirm').onclick = async (e) => {
    e.currentTarget.disabled = true
    try {
      await request('/readings/' + id, 'DELETE')
      state.drafts.delete(id)
      state.errors.delete(id)
      hideModal()
      await loadHistory()
      toast('已删除记录')
    } catch (e) {
      hideModal()
      toast(e.message)
    }
  }
}
function setTime(day, period, focus) {
  if (!validDay(day)) return
  if (state.view === 'reading' && state.current?.kind === 'horoscope') {
    return openReading({ kind: 'horoscope', sign: state.current.spec.sign, period, date: day })
  }
  state.day = day
  state.period = period
  remember()
  $('#intro').innerHTML = periodBlock()
  for (const el of document.querySelectorAll('.zodiac')) {
    const sign = state.signs.find((s) => s.id === el.dataset.sign)
    el.setAttribute('aria-label', sign.name + ' ' + $('.period-switch [aria-pressed=true]').textContent)
  }
  if (focus) $(focus)?.focus({ preventScroll: true })
}
function refreshPair(selector) {
  main.innerHTML = matchPage()
  remember()
  if (selector) $(selector)?.focus({ preventScroll: true })
}

async function onButton(button) {
  const d = button.dataset
  if (d.sign) return signReading(d.sign)
  if (d.reportShift)
    return setTime(
      move(state.day, Number(d.reportShift), state.current.spec.period),
      state.current.spec.period,
    )
  if (d.reportPeriod) {
    if (d.reportPeriod !== state.current.spec.period) return setTime(state.day, d.reportPeriod)
    return
  }
  if (d.period) return setTime(state.day, d.period, '[data-period="' + d.period + '"]')
  if (d.choose !== undefined) return chooseDialog(Number(d.choose))
  if (d.gender) {
    state.pair[Number(d.person)].gender = d.gender
    return refreshPair(`[data-person="${d.person}"][data-gender="${d.gender}"]`)
  }
  if (d.select) {
    state.pair[Number(d.person)].sign = d.select
    hideModal()
    return refreshPair(`[data-choose="${d.person}"]`)
  }
  if (d.save) return favorite(button)
  if (d.delete) return confirmDelete(button)
  if (d.suggest !== undefined) {
    const askBox = $('#question')
    askBox.value = state.current.content.prompts[Number(d.suggest)]
    state.drafts.set(state.current.id, askBox.value)
    askBox.focus()
    return
  }
  if (d.signGo) {
    const sign = state.current.spec.sign
    if (d.signGo === 'match') {
      state.pair[0].sign = sign
      location.hash = '#/match'
      return
    }
    return signReading(sign, d.signGo)
  }
  if (d.page) {
    state.history.offset = Math.max(0, state.history.offset + Number(d.page) * 15)
    await loadHistory()
    $('.filters')?.scrollIntoView({ block: 'start' })
    return
  }
  switch (d.action) {
    case 'close':
      hideModal()
      break
    case 'retry':
      await route()
      break
    case 'settings':
      await openSettings()
      break
    case 'pick-date':
      dateDialog()
      break
    case 'about':
      aboutDialog()
      break
    case 'birthday':
      birthdayDialog()
      break
    case 'prev':
    case 'next':
      setTime(
        move(state.day, d.action === 'prev' ? -1 : 1, state.period),
        state.period,
        '[data-action="' + d.action + '"]',
      )
      break
    case 'today':
      hideModal()
      setTime(state.today, state.period)
      break
    case 'swap':
      state.pair.reverse()
      refreshPair('[data-action=swap]')
      break
    case 'pair': {
      const [a, b] = state.pair
      await openReading({
        kind: 'compatibility',
        sign: a.sign,
        gender: a.gender,
        partner: b.sign,
        partner_gender: b.gender,
      })
      break
    }
    case 'toggle-filter':
      state.history.favorite = !state.history.favorite
      state.history.offset = 0
      button.setAttribute('aria-pressed', state.history.favorite)
      await loadHistory()
      break
    case 'reset-history':
      state.history = { kind: '', q: '', favorite: false, offset: 0 }
      await route()
      break
    case 'copy':
      await copyText()
      break
    case 'go-chat':
      showAI(true)
      break
    case 'go-insight':
      showAI()
      break
    case 'generate':
      await ask()
      break
    case 'retry-ai': {
      const problem = state.errors.get(state.current.id)
      if (!problem) break
      if (problem.question) $('#ask-form').requestSubmit()
      else await ask()
      break
    }
  }
}

function connectUI() {
  // Release transient form fields, including those closed with Escape.
  appModal.addEventListener('close', () => {
    if (!appModal.open) appModal.replaceChildren()
  })
  window.addEventListener('hashchange', route)
  $('.skip').onclick = (e) => {
    e.preventDefault()
    main.focus()
    main.scrollIntoView()
  }
  document.addEventListener('click', (e) => {
    const button = e.target.closest('button')
    if (button && !button.disabled) onButton(button).catch((error) => toast(error.message))
    if (e.target === appModal && !appModal.dataset.saving) hideModal()
  })
  document.addEventListener('change', (e) => {
    const el = e.target
    if (el.id === 'birth-month' || el.id === 'birth-day') renderBirthday()
    if (el.id === 'history-kind') {
      state.history.kind = el.value
      state.history.offset = 0
      loadHistory()
    }
  })
  document.addEventListener('input', (e) => {
    if (e.target.id === 'query') {
      clearTimeout(searchTimeout)
      historySerial++
      state.history.q = e.target.value
      state.history.offset = 0
      searchTimeout = setTimeout(loadHistory, 160)
    }
    if (e.target.id === 'question' && state.current) state.drafts.set(state.current.id, e.target.value)
  })
  document.addEventListener('keydown', (e) => {
    if (
      e.target.id === 'question' &&
      e.key === 'Enter' &&
      !e.shiftKey &&
      !e.isComposing &&
      e.keyCode !== 229
    ) {
      e.preventDefault()
      $('#ask-form').requestSubmit()
    }
  })
  document.addEventListener('submit', (e) => {
    e.preventDefault()
    if (e.target.id === 'date-form') {
      setTime($('#reading-date').value, state.period)
      hideModal()
    }
    if (e.target.id === 'birth-form') {
      const sign = birthdaySign($('#birth-month').value, $('#birth-day').value)
      hideModal()
      signReading(sign.id)
    }
    if (e.target.id === 'ask-form') {
      const text = $('#question').value.trim()
      if (!text) {
        $('#question').focus()
        toast('先写下你想追问的事。')
        return
      }
      state.drafts.set(state.current.id, text)
      ask(text).catch((e) => toast(e.message))
    }
  })
  function updateDate() {
    if (document.hidden) return
    const now = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai' }).format(new Date())
    if (validDay(now) && now !== state.today) {
      const tracked = state.day === state.today
      state.today = now
      if (tracked && state.view !== 'reading') state.day = now
      if (state.view === 'home') setTime(state.day, state.period)
    }
  }
  document.addEventListener('visibilitychange', updateDate)
  setInterval(updateDate, 60000)
}

async function start() {
  drawStars()
  window.addEventListener('resize', drawStars)
  $('#nav').innerHTML = siteNav
    .map(([key, name, ico, path]) => `<a href="${path}" data-view="${key}">${icon(ico, 19)}${name}</a>`)
    .join('')
  $('#records-link').innerHTML = icon('history', 19) + '<span>占卜记录</span>'
  $('#records-link').dataset.view = 'history'
  $('#preferences').innerHTML = icon('settings', 21)
  try {
    const init = await request('/start')
    Object.assign(state, init, { day: init.today })
    connectUI()
    await route()
  } catch (e) {
    main.innerHTML = empty(
      '暂时无法打开星屿',
      e.message,
      '<button class="secondary" id="restart">重新加载</button>',
    )
    $('#restart').onclick = () => location.reload()
  }
}
start()
