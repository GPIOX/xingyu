import { $, state, icon, escape as esc, modal, hideModal, request, toast } from './ui.js'

const sources = {
  environment: '环境变量',
  keychain: '钥匙串',
  windows: 'Windows 凭据',
  session: '手动 · 临时',
  remember: '手动 · 已记住',
}
const vaultNames = { macos: 'macOS 钥匙串', windows: 'Windows 凭据管理器' }
const sensitiveModel = /^(sk[-_]|opencode-key-)/i
const manual = (p) => p.source === 'session' || p.source === 'remember'

function settingsHTML(saved) {
  return `<form id="settings-form" autocomplete="off" novalidate>
    <fieldset>
      <legend>AI 服务</legend>
      <div class="providers">${saved.choices
        .map(
          (p) => `
        <label class="provider">
          <input type="radio" name="service" value="${p.id}" ${p.id === saved.provider ? 'checked' : ''}>
          <span><b>${esc(p.name)}</b><small id="source-${p.id}">${esc(sources[p.source] || '未设置')}</small></span>
          <i>${icon('check', 13)}</i>
        </label>`,
        )
        .join('')}
      </div>
    </fieldset>
    <div class="field-heading">
      <label for="api-key">API 密钥</label>
      <button type="button" id="key-reset" hidden>恢复自动读取</button>
    </div>
    <div class="secret-field">
      <span>${icon('key', 18)}</span>
      <input id="api-key" type="password" maxlength="1024" autocomplete="new-password"
        autocapitalize="off" autocorrect="off" spellcheck="false" aria-describedby="key-note"
        data-1p-ignore data-lpignore="true">
      <button class="icon-button" id="key-visibility" type="button" aria-label="显示刚输入的密钥"></button>
    </div>
    <div class="remember-line" ${saved.vault ? '' : 'hidden'}>
      <label><input id="remember-key" type="checkbox"><span>在这台电脑上记住</span></label>
      <span>${esc(vaultNames[saved.vault])}</span>
    </div>
    <p id="key-note" class="hint"></p>
    <div class="field-heading">
      <label for="model-name">模型标识</label>
      <button type="button" id="default-model">恢复默认</button>
    </div>
    <input id="model-name" type="text" maxlength="90" autocomplete="off" spellcheck="false"
      autocapitalize="off" autocorrect="off" required aria-describedby="model-note">
    <p class="hint" id="model-note"></p>
    <div id="check-status" role="status" aria-live="polite"></div>
    <div class="actions">
      <button class="secondary" id="test-model" type="button">检查模型</button>
      <button class="primary" id="save-model" type="submit">保存设置</button>
    </div>
    <p class="privacy">${icon('lock', 14)}密钥不会写入占卜记录。检查模型时仅验证当前服务，不会生成解读。</p>
  </form>`
}

export async function editSettings(redraw) {
  const at = location.hash
  const saved = await request('/settings')
  if (at !== location.hash || $('#modal').open) return
  state.settings = saved
  redraw()
  const box = modal('解读设置', settingsHTML(saved), 'settings-box')
  const form = $('#settings-form')
  const model = $('#model-name'),
    input = $('#api-key'),
    remember = $('#remember-key')
  const reset = $('#key-reset'),
    reveal = $('#key-visibility')
  const result = $('#check-status'),
    check = $('#test-model'),
    save = $('#save-model')
  const models = Object.fromEntries(saved.choices.map((p) => [p.id, p.model]))
  // Values entered here live only within this open form. The server never
  // returns a previous value, not even to repopulate a password control.
  const drafts = new Map(
    saved.choices.map((p) => [
      p.id,
      {
        value: '',
        remember: p.source === 'remember',
        reset: false,
      },
    ]),
  )
  let selected = saved.provider,
    serial = 0,
    saving = false
  const provider = () => saved.choices.find((p) => p.id === selected)
  const draft = () => drafts.get(selected)
  const isOpen = () => box.open && box.contains(form)
  function wipe(event) {
    if (event.type === 'pagehide' && isOpen()) box.close()
    box.removeEventListener('cancel', preventClose)
    ++serial
    input.value = ''
    input.type = 'password'
    drafts.clear()
    form.remove()
    window.removeEventListener('pagehide', wipe)
    box.removeEventListener('close', wipe)
  }
  window.addEventListener('pagehide', wipe)
  box.addEventListener('close', wipe)
  box.addEventListener('cancel', preventClose)
  function preventClose(event) {
    if (saving && box.contains(form)) event.preventDefault()
  }
  function setReveal(visible = false) {
    const title = visible ? '隐藏密钥' : '显示刚输入的密钥'
    input.type = visible ? 'text' : 'password'
    reveal.setAttribute('aria-label', title)
    reveal.title = title
    reveal.innerHTML = icon(visible ? 'eyeOff' : 'eye', 18)
  }
  function report(text = '', type = '') {
    result.textContent = text
    result.dataset.kind = type
  }
  function clearStatus() {
    ++serial
    check.disabled = false
    report()
  }
  function changeFor(p) {
    const d = drafts.get(p.id)
    if (d.reset) return { mode: 'auto' }
    const value = d.value.trim()
    const mode = saved.vault && d.remember ? 'remember' : 'session'
    if (value) return { mode, value }
    if (saved.vault && manual(p) && mode !== p.source) return { mode }
    return null
  }
  function showKeyInfo() {
    const p = provider(),
      d = draft(),
      auto = sources[p.auto_source],
      edit = changeFor(p)
    const name = p.name
    const entered = !!d.value.trim()
    const autoPlaceholder = auto ? '留空使用' + auto + '中的密钥' : '请手动填写 ' + name + ' 的 API 密钥'
    input.placeholder = manual(p) && !d.reset ? '已设置，填入新密钥可更换' : autoPlaceholder
    reveal.disabled = !entered
    if (!entered) setReveal()
    reset.hidden = !manual(p) && !d.value
    reset.textContent = d.reset ? '撤销恢复' : manual(p) ? '恢复自动读取' : '取消填写'
    remember.disabled = d.reset || (!entered && !manual(p))
    remember.checked = d.remember && !d.reset
    let note
    if (d.reset) {
      note =
        '保存后移除星屿的手动密钥。' + (auto ? '将改用' + auto + '。' : '当前没有可自动读取的密钥。')
    } else if (edit?.mode === 'remember') {
      note = '保存到独立的系统凭据中，不影响已有的自动读取条目。'
    } else if (edit?.mode === 'session' && p.source === 'remember') {
      note = '保存时会移除星屿记住的密钥。这次使用的密钥将在停止服务后清空。'
    } else if (entered || p.source === 'session') {
      note = '仅本次运行有效。停止服务后清除，下一次会自动读取。'
    } else if (p.source === 'remember') {
      note = '已在系统中记住。可以直接更换，已保存的密钥不会回显。'
    } else if (auto) {
      note = '已在' + auto + '中找到密钥。手动填写后优先使用新密钥。'
    } else {
      note = '未找到自动密钥。填写后可以先检查模型，再保存。'
    }
    if (!saved.vault && !d.reset) note = '手动密钥仅本次运行有效。长期使用可设置环境变量。'
    $('#key-note', form).textContent = note
    $('#key-note', form).classList.toggle(
      'warning',
      d.reset || (p.source === 'remember' && edit?.mode === 'session'),
    )
    for (const item of saved.choices) {
      const label = $('#source-' + item.id, form)
      const changed = !!changeFor(item) || item.model !== models[item.id]
      label.classList.toggle('pending-edit', changed)
      label.textContent = changed ? '待保存' : sources[item.source] || '未设置'
    }
  }
  function modelNote() {
    const alias = selected === 'deepseek' && model.value.trim() === 'deepseek-v4.1-flash'
    $('#model-note', form).textContent =
      selected === 'opencode'
        ? provider().name === 'OpenCode Go'
          ? 'Go 订阅主要面向编程助手。星座解读可选择 DeepSeek 直连。'
          : '使用 OpenCode Console 按量计费，余额与 Go 订阅分开。'
        : alias
          ? '直连使用 deepseek-flash，对应 DeepSeek V4.1 Flash。'
          : '填写模型名称，如 ' + provider().default + '。'
  }
  function sync() {
    clearStatus()
    selected = form.elements.service.value
    input.value = draft().value
    setReveal()
    model.value = models[selected]
    showKeyInfo()
    modelNote()
  }
  function readInputs() {
    const d = draft()
    const changed = d.value !== input.value
    d.value = input.value
    if (changed && d.value) d.reset = false
    models[selected] = model.value.trim()
  }
  form.addEventListener('change', (e) => {
    if (e.target.name === 'service') {
      readInputs()
      sync()
    }
  })
  input.oninput = () => {
    readInputs()
    clearStatus()
    showKeyInfo()
  }
  reveal.onclick = () => {
    setReveal(input.type === 'password')
    input.focus({ preventScroll: true })
  }
  remember.onchange = () => {
    draft().remember = remember.checked
    clearStatus()
    showKeyInfo()
  }
  reset.onclick = () => {
    const d = draft(),
      p = provider()
    d.reset = manual(p) && !d.reset
    d.value = ''
    d.remember = p.source === 'remember'
    sync()
  }
  model.oninput = () => {
    readInputs()
    clearStatus()
    modelNote()
    showKeyInfo()
  }
  $('#default-model', form).onclick = () => {
    models[selected] = provider().default
    model.value = models[selected]
    clearStatus()
    modelNote()
    showKeyInfo()
  }

  function validate(items) {
    readInputs()
    for (const p of items) {
      const id = p.id,
        d = drafts.get(id),
        name = models[id]
      const value = d.value.trim()
      let problem = ''
      if (
        sensitiveModel.test(name) ||
        [...drafts.values()].some((x) => x.value.trim() && x.value.trim() === name)
      ) {
        problem = '这里填写模型名称，请勿粘贴密钥。'
      } else if (!/^[a-zA-Z0-9][a-zA-Z0-9_.:/-]{0,89}$/.test(name)) {
        problem = '请检查模型标识，只能使用英文字母、数字和 . _ : / -。'
      }
      if (problem || (d.value && !/^[\x21-\x7e]+$/.test(value))) {
        form.elements.service.value = id
        sync()
        report(problem || '请检查 API 密钥，不能包含空格或换行。', 'error')
        ;(problem ? model : input).focus()
        return false
      }
    }
    return true
  }

  check.onclick = async () => {
    if (saving || !validate([provider()])) return
    const credential = changeFor(provider())
    if (
      (!credential && !provider().source) ||
      (credential?.mode === 'auto' && !provider().auto_source)
    ) {
      report('未找到自动密钥，请先在上方填写 API 密钥。', 'error')
      input.focus()
      return
    }
    const n = ++serial
    check.disabled = true
    report('正在验证密钥并读取模型列表…')
    try {
      const res = await request('/settings/check', 'POST', {
        provider: selected,
        model: models[selected],
        revision: saved.revision,
        credential,
      })
      if (n === serial && isOpen())
        report(
          '已在服务的模型列表中找到 ' + res.api_model + '。' + (credential ? '新设置尚未保存。' : ''),
          'success',
        )
    } catch (e) {
      if (n === serial && isOpen()) report(e.message, 'error')
    } finally {
      if (n === serial && isOpen()) check.disabled = false
    }
  }
  form.onsubmit = async (e) => {
    e.preventDefault()
    if (saving || !validate(saved.choices)) return
    const credentials = {}
    for (const p of saved.choices) {
      const edit = changeFor(p)
      if (edit) credentials[p.id] = edit
    }
    ++serial
    saving = true
    box.dataset.saving = 'true'
    setReveal()
    const buttons = [...box.querySelectorAll('input,button')].filter((el) => !el.disabled)
    for (const el of buttons) el.disabled = true
    save.textContent = '保存中…'
    report()
    try {
      state.settings = await request('/settings', 'PUT', {
        provider: selected,
        models,
        credentials,
        revision: saved.revision,
      })
      if (state.current) state.errors.delete(state.current.id)
      redraw()
      if (isOpen()) hideModal()
      toast(state.settings.notice || '已保存解读设置')
    } catch (e) {
      if (isOpen()) report(e.message, 'error')
    } finally {
      delete box.dataset.saving
      saving = false
      for (const el of buttons) el.disabled = false
      check.disabled = false
      save.textContent = '保存设置'
    }
  }
  sync()
  if (!provider().source) input.focus({ preventScroll: true })
  if (saved.notice) report(saved.notice, 'error')
}
