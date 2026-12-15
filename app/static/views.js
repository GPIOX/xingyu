import {
  $,
  state,
  heading,
  byId,
  icon,
  escape as esc,
  imageFor,
  dateText,
  move,
  validDay,
  modal,
  birthdaySign,
  pad,
  empty,
} from './ui.js'

export const periods = [
  ['day', '每日运势', 'sun', '日'],
  ['week', '每周运势', 'moon', '周'],
  ['month', '每月运势', 'planet', '月'],
]
export function periodBlock() {
  const { day, today, period } = state
  const unit = periods.find((p) => p[0] === period)[3]
  const isCurrent = dateText(day, period) === dateText(today, period)
  const todayTitle = { day: '今日星运', week: '本周星运', month: '本月星运' }
  const otherTitle = { day: '每日星运', week: '每周星运', month: '每月星运' }
  return `${heading((isCurrent ? todayTitle : otherTitle)[period])}
    <div class="date-select">
      <button class="icon-button" data-action="prev" aria-label="上一${unit}" ${validDay(move(day, -1, period)) ? '' : 'disabled'}>${icon('left', 16)}</button>
      <button class="date-button" data-action="pick-date" title="选择日期">${esc(dateText(day, period))}</button>
      <button class="icon-button" data-action="next" aria-label="下一${unit}" ${validDay(move(day, 1, period)) ? '' : 'disabled'}>${icon('right', 16)}</button>
      ${isCurrent ? '' : '<button class="return-today" data-action="today">回到今天</button>'}
    </div>
    <div class="switch period-switch" role="group" aria-label="运势周期">
      ${periods.map(([id, title, ico]) => `<button data-period="${id}" aria-pressed="${period === id}">${icon(ico, 18)}${title}</button>`).join('')}
    </div>`
}

export function grid(isAtlas = false) {
  const cards = state.signs
    .map(
      (
        s,
      ) => `<button class="zodiac" data-sign="${s.id}" aria-label="${s.name} ${isAtlas ? '性格解析' : periods.find((p) => p[0] === state.period)[1]}">
      <span class="zodiac-glyph" aria-hidden="true">${s.glyph}&#xfe0e;</span>
      <span class="zodiac-art">${imageFor(s.id, 'card-art')}</span>
      <span class="zodiac-name">${s.name}</span>
      <span class="zodiac-dates">${s.start} <span>–</span> ${s.end}</span>
      ${isAtlas ? `<span class="zodiac-traits">${s.traits}</span>` : ''}
    </button>`,
    )
    .join('')
  return `<section class="intro ${isAtlas ? 'atlas-intro' : ''}" id="intro">
    ${isAtlas ? heading('星座图鉴') + '<p class="lead">从十二星座的个性、天赋与盲点，读懂自己与身边的人。</p>' : periodBlock()}
    </section>
    <section class="zodiac-section ${isAtlas ? 'atlas-grid' : ''}" aria-label="选择你的星座">
      <div class="zodiac-grid">${cards}</div>
      <button class="birthday-link" data-action="birthday">${icon('calendar', 17)}不知道自己的星座？<span>按生日查询</span>${icon('right', 14)}</button>
    </section>`
}

export function dateDialog() {
  modal(
    '选择日期',
    `<form id="date-form">
      <label for="reading-date">想看看哪一天的星运？</label>
      <input id="reading-date" type="date" min="2000-01-01" max="2099-12-31" value="${state.day}" required>
      <div class="actions"><button class="secondary" type="button" data-action="today">今天</button><button class="primary">查看星运</button></div>
    </form>`,
    'compact',
  )
}
export function birthdayDialog() {
  modal(
    '按生日查询星座',
    `<form id="birth-form">
    <p class="hint">选择公历生日的月和日。生日仅用于本次查询。</p>
    <div class="birth-fields">
      <select id="birth-month" aria-label="出生月份">${Array.from({ length: 12 }, (_, i) => `<option value="${i + 1}">${i + 1} 月</option>`).join('')}</select>
      <select id="birth-day" aria-label="出生日期"></select>
    </div>
    <div id="birth-result" aria-live="polite"></div>
    <p class="hint">日期按常用星座区间估算。交界日前后的太阳星座可能随出生年份和时刻变化。</p>
    <button class="primary wide">${state.view === 'atlas' ? '查看性格解析' : '查看星座运势'}${icon('right', 16)}</button>
  </form>`,
    'compact',
  )
  $('#birth-month').value = Number(state.today.slice(5, 7))
  renderBirthday(Number(state.today.slice(8, 10)))
}
export function renderBirthday(initial) {
  const m = Number($('#birth-month').value),
    target = $('#birth-day')
  const days = new Date(Date.UTC(2000, m, 0)).getUTCDate()
  const day = Math.min(days, initial || Number(target.value) || 1)
  target.innerHTML = Array.from(
    { length: days },
    (_, i) => `<option value="${i + 1}">${i + 1} 日</option>`,
  ).join('')
  target.value = day
  const s = birthdaySign(m, day)
  $('#birth-result').innerHTML =
    `${imageFor(s.id)}<div><h3>${s.name}</h3><p>${s.start} – ${s.end}</p></div>`
}

export function matchPage() {
  return `<section class="intro secondary-intro">${heading('星座配对')}<p class="lead">选出你们的星座，看看彼此的吸引力和相处方式。</p></section>
    <section class="pair-wrap">
      <div class="pair-board">
        ${pairCard(0)}
        <div class="pair-bridge">
          <div class="linked-stars">${icon('match', 45)}</div>
          <button class="icon-button swap" data-action="swap" title="交换双方" aria-label="交换双方">${icon('swap', 21)}</button>
        </div>
        ${pairCard(1)}
      </div>
      <button class="primary match-go" data-action="pair">${icon('sparkles')}查看配对解析</button>
      <p class="hint">性别只影响称呼，也可以选择「不限」。</p>
    </section>`
}
function pairCard(i) {
  const { sign, gender } = state.pair[i],
    s = byId(sign)
  return `<article class="pair-card glass">
    <div class="pair-label">${icon('shine', 11)}${i ? '对方的星座' : '我的星座'}${icon('shine', 11)}</div>
    <button class="pair-choice" data-choose="${i}" aria-label="${i ? '选择对方的星座' : '选择我的星座'}，当前${s.name}">
      ${imageFor(s.id, 'pair-art')}
      <span class="choice-name">${s.name}${icon('down', 17)}</span>
      <span class="zodiac-dates">${s.start} – ${s.end}</span>
    </button>
    <div class="switch gender" role="group" aria-label="${i ? '对方的性别' : '我的性别'}">
      ${[
        ['female', '女生'],
        ['male', '男生'],
        ['unspecified', '不限'],
      ]
        .map(
          ([key, n]) =>
            `<button data-person="${i}" data-gender="${key}" aria-pressed="${gender === key}">${n}</button>`,
        )
        .join('')}
    </div>
  </article>`
}
export function chooseDialog(i) {
  const current = state.pair[i].sign
  modal(
    i ? '选择对方的星座' : '选择我的星座',
    `<div class="picker">
      ${state.signs.map((s) => `<button data-person="${i}" data-select="${s.id}" aria-pressed="${s.id === current}">${imageFor(s.id)}<span>${s.name}</span><small>${s.start} – ${s.end}</small></button>`).join('')}
      </div>`,
    'sign-picker',
  )
}

export function historyPage() {
  const { kind, q, favorite } = state.history
  return `<section class="intro secondary-intro">${heading('占卜记录')}<p class="lead">重读一段星运，或接着上一次的对话。</p></section>
    <section class="archive">
      <div class="filters">
        <label class="search">${icon('search', 18)}<input id="query" type="search" maxlength="100" placeholder="搜索星座、日期或对话" value="${esc(q)}" aria-label="搜索记录"></label>
        <select aria-label="记录类型" id="history-kind">${[
          ['', '全部类型'],
          ['horoscope', '星座运势'],
          ['compatibility', '星座配对'],
          ['personality', '星座图鉴'],
        ]
          .map(([v, n]) => `<option value="${v}" ${v === kind ? 'selected' : ''}>${n}</option>`)
          .join('')}</select>
        <button class="secondary filter-star" data-action="toggle-filter" aria-pressed="${favorite}">${icon('save', 16)}仅收藏</button>
      </div>
      <div id="archive-list" aria-live="polite" aria-busy="true"></div>
    </section>`
}
export function renderHistory({ items, total }) {
  if (!total) {
    const filtering = state.history.kind || state.history.q || state.history.favorite
    return filtering
      ? empty(
          '没有找到匹配的记录',
          '可以换个关键词，或清除筛选条件。',
          '<button class="secondary" data-action="reset-history">清除筛选</button>',
        )
      : empty(
          '还没有占卜记录',
          '查看星座运势、配对或性格解析后，记录会自动保存在本机。',
          '<a class="primary" href="#/">去看星运</a>',
        )
  }
  const list = items
    .map((row) => {
      const { sign, partner } = row.spec
      const t = new Date(row.updated_at)
      const time = `${t.getFullYear()}.${pad(t.getMonth() + 1)}.${pad(t.getDate())} ${pad(t.getHours())}:${pad(t.getMinutes())}`
      return `<article class="history-row glass">
      <a href="#/reading/${row.id}?from=history">
        <div class="thumbs ${partner ? 'duo' : ''}">${imageFor(sign)}${partner ? imageFor(partner) : ''}</div>
        <div class="history-text">
          <h3>${esc(row.title)}</h3>
          <p>${esc(row.subtitle)}</p>
          <small>${time}${row.questions ? '　·　' + row.questions + ' 次追问' : ''}${row.has_insight ? '　·　AI 详解' : ''}</small>
        </div>
      </a>
      <div class="history-tools">
        <button data-save="${row.id}" aria-pressed="${row.favorite}" class="icon-button save" title="${row.favorite ? '取消收藏' : '收藏'}" aria-label="${row.favorite ? '取消收藏' : '收藏'}${esc(row.title)}">${icon('save', 19)}</button>
        <button class="icon-button delete" data-delete="${row.id}" aria-label="删除${esc(row.title)}" title="删除">${icon('trash', 18)}</button>
      </div>
    </article>`
    })
    .join('')
  const last = state.history.offset + items.length
  return `<div class="archive-title">共 ${total} 条记录</div>${list}
    ${total > 15 ? `<div class="pages"><button class="secondary" data-page="-1" ${state.history.offset === 0 ? 'disabled' : ''}>上一页</button><span>${state.history.offset + 1} – ${last}</span><button class="secondary" data-page="1" ${last >= total ? 'disabled' : ''}>下一页</button></div>` : ''}`
}
export function aboutDialog() {
  modal(
    '星屿如何解读星座',
    `<article class="about">
    <h3>从太阳星座开始</h3><p>大众星座运势常把出生时太阳所在的黄道星座作为起点。星屿采用回归黄道，把黄道均分为十二段，按常见公历日期近似查询。没有使用出生时刻和地点，因此不会计算个人上升星座或完整星盘。</p>
    <h3>本地计算的星象</h3><p>用 Astronomy Engine 计算地心视黄经、月相和照明比例。以你的太阳星座为第一宫，按整宫排列。日运取北京时间正午，周运取周四正午，月运取 15 日正午，分别参考月亮、水星与太阳。分时提示在对应时刻另行采样。比较这些时刻月亮与其他星体的黄经夹角，若与 0°、60°、90°、120° 或 180° 的偏差在 4° 以内，展示最接近的一组。</p>
    <h3>如何看待配对</h3><p>配对参考双方的元素、模式与黄道间隔。性格和相处建议属于文化联想，无法预测一段感情的结果，也不作为投资或其他重大决定的依据。</p>
    <h3>关于记录与 AI</h3><p>首次查看的内容来自本地规则，自动保存到这台电脑。只有点击「生成深度解析」或发送追问时，才将该记录相关内容交给你选择的服务。追问会带上本记录里当前模型的详解（如没有则用最近一份）和至多六轮对话。支持自动读取或手动填写密钥。手动密钥仅在本次运行中生效，也可以选择存入系统凭据。</p>
    <div class="references"><a href="https://www.astro.com/astrowiki/en/Popular_Astrology" target="_blank" rel="noreferrer">太阳星座入门 ↗</a><a href="https://github.com/cosinekitty/astronomy" target="_blank" rel="noreferrer">天文计算库 ↗</a><a href="https://link.springer.com/article/10.1186/s41118-020-00103-5" target="_blank" rel="noreferrer">配对实证研究 ↗</a></div>
    </article>`,
    'about-modal',
  )
}
