import { editSettings } from './settings.js'
import {
  $,
  state,
  icon,
  byId,
  imageFor,
  escape as esc,
  kindPaths,
  kindNames,
  activeService,
  label,
  modal,
  request,
  toast,
  validDay,
  move,
} from './ui.js'

const isInsight = (m) => m.role === 'insight'
function cachedService(row) {
  const p = activeService()
  return row.messages.find((m) => isInsight(m) && m.provider === p.id && m.model === p.model)
}
const serviceName = (key) => state.settings.choices.find((item) => item.id === key)?.name || key
const paragraph = (text) => `<p>${esc(text)}</p>`
function chapterParagraph(text) {
  if (/^(单身|有伴)　/.test(text)) {
    return `<p class="situation"><b>${esc(text.slice(0, 2))}</b>${esc(text.slice(3))}</p>`
  }
  return paragraph(text)
}
const written = (text) =>
  text
    .split(/\n+/)
    .filter((x) => x.trim())
    .map((t) => {
      const clean = t
        .trim()
        .replace(/^#{1,4}\s*/, '')
        .replace(/\*\*/g, '')
      return clean.length <= 18 && !/[，。！？；.!?]$/.test(clean)
        ? `<h4>${esc(clean)}</h4>`
        : paragraph(clean)
    })
    .join('')

function aspectNote(aspect) {
  if (!aspect) return ''
  return (
    '<p class="aspect-detail">' +
    esc(aspect.time) +
    ' · 月亮与' +
    esc(aspect.planet) +
    '的黄经夹角为 ' +
    aspect.degrees.toFixed(2) +
    '°，接近' +
    esc(aspect.aspect) +
    '（' +
    aspect.exact +
    '°）。</p>'
  )
}

function reportTime(row) {
  const p = row.spec.period
  const unit = { day: '日', week: '周', month: '月' }[p]
  return `<div class="report-time" role="group" aria-label="切换本星座运势">
    <button class="icon-button" data-report-shift="-1" aria-label="上一${unit}" ${validDay(move(state.day, -1, p)) ? '' : 'disabled'}>${icon('left', 16)}</button>
    <div>${[
      ['day', '日运'],
      ['week', '周运'],
      ['month', '月运'],
    ]
      .map(
        ([key, label]) =>
          `<button aria-pressed="${key === p}" data-report-period="${key}">${label}</button>`,
      )
      .join('')}</div>
    <button class="icon-button" data-report-shift="1" aria-label="下一${unit}" ${validDay(move(state.day, 1, p)) ? '' : 'disabled'}>${icon('right', 16)}</button>
  </div>`
}

export function readingPage(row) {
  const { kind, spec, content: c } = row
  const from = new URLSearchParams(location.hash.split('?')[1]).get('from')
  const back = from === 'history' ? 'history' : kindPaths[kind]
  const s = byId(spec.sign)
  return `<section class="report">
    <div class="report-bar">
      <a class="text-link" href="#/${back === 'home' ? '' : back}">${icon('back', 18)}返回${back === 'history' ? kindNames.history : kindNames[kind]}</a>
      ${spec.period ? reportTime(row) : ''}
      <div class="report-actions">
        <button class="text-link" data-action="copy" aria-label="复制解读">${icon('copy', 17)}<span>复制</span></button>
        <button class="text-link save" data-save="${row.id}" aria-pressed="${row.favorite}">${icon('save', 17)}${row.favorite ? '已收藏' : '收藏'}</button>
      </div>
    </div>
    <section class="report-top glass">
      <div class="report-art ${spec.partner ? 'pair-artwork' : ''}">${imageFor(spec.sign, 'cover')}${spec.partner ? imageFor(spec.partner, 'cover') : ''}</div>
      <div class="report-summary">
        ${label(row.title)}
        ${spec.period ? `<button class="report-date calendar-trigger" title="选择日期" data-action="pick-date">${icon('calendar', 15)}${esc(row.subtitle)}</button>` : `<div class="report-date">${esc(row.subtitle)}</div>`}
        <h1>${c.headline
          .split(/(?<=，)/)
          .map((phrase) => '<span class="phrase">' + esc(phrase) + '</span>')
          .join('')}</h1>
        <p>${esc(c.intro)}</p>
        <div class="facts">${c.facts.map(([k, v]) => `<div><span>${esc(k)}</span><strong>${esc(v)}</strong></div>`).join('')}</div>
      </div>
    </section>
    <div class="reader-shortcuts">
      <span class="autokeep">${icon('check', 16)}已保存至本机</span>
      <button class="text-link" data-action="go-chat">${icon('chat', 17)}追问</button>
      <button class="light-ai" data-action="go-insight">${icon('sparkles', 17)}<span id="short-label">${cachedService(row) ? '查看 AI 详解' : 'AI 深度解析'}</span></button>
    </div>
    <div class="details glass">
      <div class="content-grid">${c.sections
        .map(
          (s) => `<section class="chapter">
        <h2>${icon(s.icon, 23)}${esc(s.title)}</h2>
        <span class="caption">${esc(s.tagline)}</span>
        ${s.paragraphs.map(chapterParagraph).join('')}
      </section>`,
        )
        .join('')}</div>
      ${
        c.portraits
          ? `<section class="portraits">
        <h2>${icon('book', 22)}性格对照</h2>
        <div class="portrait-list">${c.portraits
          .map(
            (x) => `<article>
          <div class="portrait-top">${imageFor(x.sign)}<div>
            <h3>${esc(x.side)} · ${esc(x.name)}</h3>
            <span>${esc(x.tags)}</span></div></div>
          <p><b>优势</b>${esc(x.gift)}</p>
          <p><b>盲点</b>${esc(x.blind)}</p>
        </article>`,
          )
          .join('')}</div>
      </section>`
          : ''
      }
      ${
        c.rhythm
          ? `<section class="rhythm"><h2>${icon('planet', 23)}${esc(c.rhythm_title)}</h2>
      <div class="rhythm-grid">${c.rhythm.map((r) => `<div><h3>${esc(r.label)}</h3><small>${esc(r.detail)}</small>${paragraph(r.text)}</div>`).join('')}</div></section>`
          : ''
      }
      ${
        c.sky
          ? `<details class="sky"><summary>${icon('moon', 18)}星象依据 <span>${esc(c.sky.time)} · 北京时间</span>${icon('down', 17)}</summary>
        <div class="planet-data">${c.sky.planets.map((p) => `<div><span>${p.planet}</span>${p.sign} ${p.degree.toFixed(1)}°</div>`).join('')}</div>${aspectNote(c.sky.aspect)}</details>`
          : ''
      }
      <div class="report-note">${icon('info', 16)}<p>${esc(c.note)}</p></div>
    </div>
    <div id="ai-area" class="glass">${aiArea(row)}</div>
    <div class="related">
      ${kind === 'personality' ? `<button class="text-link" data-sign-go="horoscope">${icon('sun', 18)}查看${s.name}运势</button>` : `<button class="text-link" data-sign-go="personality">${icon('book', 18)}查看${s.name}性格</button>`}
      ${kind === 'compatibility' ? '<a href="#/match" class="text-link">换一组配对</a>' : `<button class="text-link" data-sign-go="match">${icon('match', 20)}试试星座配对</button>`}
    </div>
  </section>`
}

function aiArea(row) {
  const service = activeService(),
    ongoing = state.pending.get(row.id),
    error = state.errors.get(row.id)
  const cached = cachedService(row)
  const existing = row.messages.filter(isInsight)
  const turns = row.messages.filter((m) => !isInsight(m))
  return `<div class="ai-toolbar">
    <h2>${icon('sparkles', 24)}AI 深度解析</h2>
    <button class="choose-model" data-action="settings">${esc(service.name)} · ${esc(service.model)} ${icon('settings', 16)}</button>
  </div>
  ${existing
    .map(
      (m) => `<article class="insight" id="insight-${m.id}">
      <div class="byline">${esc(serviceName(m.provider))} · ${esc(m.model)}</div>
      ${written(m.text)}
  </article>`,
    )
    .join('')}
  ${
    !service.source && !ongoing
      ? `<div class="generate setup-key">
    <p>还没有找到 ${esc(service.name)} 的密钥。可以手动填写，也可以切换服务。</p>
    <button class="primary" data-action="settings">${icon('key', 17)}填写 API 密钥</button>
  </div>`
      : ''
  }
  ${
    !cached && !ongoing && service.source
      ? `<div class="generate">
      <p>${existing.length ? '也可以用当前模型再解读一次。' : '结合这份记录，展开更细致的情境分析和行动建议。'}</p>
      <button class="primary" data-action="generate">${icon('shine', 16)}生成深度解析</button>
  </div>`
      : ''
  }
  ${ongoing?.question === null ? waitLine('正在撰写深度解析…') : ''}
  ${error && !error.question ? errorBox(error) : ''}
  <section class="thread" id="conversation">
    <h3>${icon('chat', 20)}继续追问</h3>
    <div class="messages" aria-live="polite">
      ${turns.map((m) => (m.role === 'user' ? `<div class="question">${esc(m.text)}</div>` : `<article class="answer"><div class="byline">${icon('shine', 13)} ${esc(serviceName(m.provider))} · ${esc(m.model)}</div>${written(m.text)}</article>`)).join('')}
      ${ongoing?.question ? `<div class="question">${esc(ongoing.question)}</div>${waitLine('正在回复…')}` : ''}
    </div>
    ${!ongoing ? `<div class="suggestions">${row.content.prompts.map((q, i) => `<button data-suggest="${i}">${esc(q)}</button>`).join('')}</div>` : ''}
    ${error?.question ? errorBox(error) : ''}
    <form id="ask-form">
      <textarea id="question" rows="2" maxlength="1200" required placeholder="想再了解什么？" aria-label="追问内容" ${ongoing ? 'disabled' : ''}>${ongoing ? '' : esc(state.drafts.get(row.id))}</textarea>
      <button class="send" type="submit" aria-label="发送追问" title="发送追问" ${ongoing ? 'disabled' : ''}>${icon('send', 19)}</button>
    </form>
    <p class="privacy">${icon('lock', 13)}点击生成或发送时，相关解读与对话会交给选定的服务，可能消耗 API 额度。</p>
  </section>`
}
const waitLine = (s) => `<div class="pending" role="status"><i></i>${s}</div>`
const errorBox = (error) =>
  `<div role="alert" class="service-error">${esc(error.message)}<button data-action="settings">调整设置</button><button data-action="retry-ai">重试</button></div>`

function redraw() {
  if (state.view !== 'reading' || !state.current || !$('#ai-area')) return
  $('#ai-area').innerHTML = aiArea(state.current)
  $('#short-label').textContent = cachedService(state.current) ? '查看 AI 详解' : 'AI 深度解析'
}
export function showAI(ask = false) {
  const match = cachedService(state.current)
  const node = ask ? $('#question') : match ? $('#insight-' + match.id) : $('#ai-area')
  if (ask) node.focus({ preventScroll: true })
  node.scrollIntoView({ block: ask ? 'center' : 'start' })
}

export async function ask(question = null) {
  const row = state.current
  if (!row || state.pending.has(row.id)) return
  const p = activeService()
  if (question === null && cachedService(row)) {
    showAI()
    return
  }
  if (!p.source) {
    await openSettings()
    return
  }
  const id = row.id
  state.pending.set(id, { question })
  state.errors.delete(id)
  redraw()
  if (question) $('#question')?.scrollIntoView({ block: 'nearest' })
  try {
    const updated = await request('/readings/' + id + '/messages', 'POST', {
      question,
      provider: p.id,
      revision: state.settings.revision,
      model: p.model,
      last_id: row.messages.at(-1)?.id || 0,
    })
    if (question) state.drafts.delete(id)
    if (state.current?.id === id) state.current = updated
    else toast('已生成解读，保存在占卜记录中。')
  } catch (err) {
    state.errors.set(id, { question, message: err.message })
    if (state.current?.id !== id) toast(err.message)
  } finally {
    state.pending.delete(id)
    if (state.current?.id === id) {
      const atBox = $('#ai-area')?.getBoundingClientRect()
      const paused = atBox && (atBox.top > innerHeight || atBox.bottom < 0)
      redraw()
      if (!paused) {
        const target = $('.service-error') || (!question ? $('#ai-area') : $('.answer:last-child'))
        target?.scrollIntoView({ block: 'nearest' })
      }
    }
  }
}
export async function copyText() {
  const r = state.current,
    c = r.content
  const out = [
    r.title,
    r.subtitle,
    c.headline,
    c.intro,
    ...c.facts.map(([a, b]) => a + ' · ' + b),
    ...c.sections.flatMap((s) => ['\n' + s.title + '　' + s.tagline, ...s.paragraphs]),
    ...(c.portraits || []).flatMap((x) => [
      '\n' + x.side + ' · ' + x.name,
      '优势　' + x.gift,
      '盲点　' + x.blind,
    ]),
    ...(c.rhythm || []).flatMap((t) => ['\n' + t.label + '　' + t.detail, t.text]),
    ...r.messages.filter(isInsight).map((m) => '\nAI 详解 · ' + m.model + '\n' + m.text),
    '\n' + c.note,
  ].join('\n')
  try {
    await navigator.clipboard.writeText(out)
    toast('已复制解读，不含私人追问。')
  } catch {
    modal(
      '复制解读',
      `<textarea aria-label="解读全文" class="copy-text" readonly>${esc(out)}</textarea>`,
    )
    $('.copy-text').select()
  }
}

export function openSettings() {
  return editSettings(redraw)
}
