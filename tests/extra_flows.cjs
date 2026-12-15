// Called by browser.cjs with a disposable DB and simulated Windows credential store.
const assert = require('node:assert/strict')

async function credentials(page, engine) {
  const el = (s) => page.locator(s)
  const open = async () => {
    await el('#preferences').click()
    await el('#api-key').waitFor()
  }
  const close = async () => {
    await page.keyboard.press('Escape')
    await el('#settings-form').waitFor({ state: 'detached' })
  }
  const save = async () => {
    await el('#save-model').click()
    await el('#settings-form').waitFor({ state: 'detached' })
  }
  const provider = (name) => el('.provider:has([value=' + name + '])').click()
  const status = (part) => el('#check-status').filter({ hasText: part }).waitFor()
  const settings = async () => {
    const r = await page.request.get('/api/settings')
    const data = await r.text()
    assert.doesNotMatch(data, /-demo-|reject-vault-write|invalid-candidate/)
    return JSON.parse(data)
  }
  const key = el('#api-key'),
    remember = el('#remember-key')
  const test = (part) =>
    el('#test-model')
      .click()
      .then(() => status(part))
  const manual = 'opencode-demo-temporary'
  const other = 'openai-demo-remembered'
  const baseline = await settings()
  assert.equal(baseline.vault, 'windows')
  await open()
  for (const w of [320, 360, 390, 519, 520, 521, 565, 580, 581, 711, 820, 1024, 1440]) {
    await page.setViewportSize({ width: w, height: w < 580 ? 720 : 850 })
    assert(
      await el('dialog').evaluate((e) => e.scrollWidth <= e.clientWidth + 1),
      'settings overflows at ' + w,
    )
    assert(
      await el('.provider').evaluateAll((items) =>
        items.every((el) => el.scrollWidth <= el.clientWidth + 1),
      ),
    )
  }
  await page.setViewportSize({ width: 390, height: 844 })
  assert.equal(await key.inputValue(), '')
  assert.equal(await key.getAttribute('type'), 'password')
  assert(await el('#key-visibility').isDisabled())
  await provider('opencode')
  assert.match(await key.getAttribute('placeholder'), /请手动填写/)
  await test('先在上方填写')
  await key.fill('a space')
  await test('不能包含空格')
  await key.fill('invalid-candidate')
  await test('密钥验证失败')
  await key.fill(manual)
  await el('#key-visibility').click()
  assert.equal(await key.getAttribute('type'), 'text')
  await provider('openai')
  assert.equal(await key.inputValue(), '')
  assert.equal(await key.getAttribute('type'), 'password')
  await provider('opencode')
  assert.equal(await key.inputValue(), manual)
  assert.equal(await key.getAttribute('type'), 'password')
  await test('新设置尚未保存')
  assert.deepEqual(await settings(), baseline)
  await close()
  assert(!(await page.evaluate((token) => document.documentElement.innerHTML.includes(token), manual)))
  assert.deepEqual(await settings(), baseline)

  await open()
  await provider('opencode')
  assert.equal(await key.inputValue(), '')
  await key.fill(manual)
  await provider('openai')
  await key.fill('reject-vault-write')
  await remember.check()
  await el('#save-model').click()
  await status('系统拒绝保存')
  assert.deepEqual(await settings(), baseline)
  assert.equal(await key.inputValue(), 'reject-vault-write')
  await key.fill(other)
  await test('已在服务的模型列表中找到')
  await provider('opencode')
  await save()
  const edited = await settings()
  assert.equal(edited.provider, 'opencode')
  assert.deepEqual(
    edited.choices.map((p) => p.source),
    ['remember', 'session', 'environment'],
  )
  await page.reload()
  await el('.zodiac').last().waitFor()
  await open()
  assert.equal(await key.inputValue(), '')
  assert.equal(await remember.isChecked(), false)
  assert.match(await el('#key-note').innerText(), /本次运行/)
  await test('已在服务的模型列表中找到')
  await provider('openai')
  assert.equal(await key.inputValue(), '')
  assert(await remember.isChecked())
  assert.match(await el('#key-note').innerText(), /不会回显/)
  await key.fill('openai-demo-new')
  await test('新设置尚未保存')
  await provider('opencode')
  await save()
  assert(await page.evaluate(() => !localStorage.length && !sessionStorage.length))
  console.log(
    engine,
    '✓ masked manual entry, missing credentials, test-before-save, failed write rollback, separation',
  )

  // A second tab changes the credential for the same provider and model.
  const second = await page.context().newPage()
  second.setDefaultTimeout(8500)
  try {
    await second.goto('/')
    await second.locator('.zodiac').last().waitFor()
    await second.locator('#preferences').click()
    await second.locator('#api-key').waitFor()
    await el('[data-sign=taurus]').click()
    await el('.report-top').waitFor()
    await second.locator('#api-key').fill('opencode-demo-updated')
    await second.locator('#save-model').click()
    await second.locator('#settings-form').waitFor({ state: 'detached' })
    await el('[data-action=generate]').click()
    await el('.service-error').filter({ hasText: '设置有变动' }).waitFor()
    await el('.service-error [data-action=settings]').click()
    await test('已在服务的模型列表中找到')
    await save()
    await el('[data-action=generate]').click()
    await el('.insight').filter({ hasText: '手动密钥' }).waitFor()
    await el('#question').fill('这是私人的追问')
    await el('#question').press('Shift+Enter')
    await el('#question').pressSequentially('test')
    await el('#question').press('Enter')
    await el('.answer').waitFor()
    await page.evaluate(() => {
      Object.defineProperty(navigator, 'clipboard', {
        configurable: true,
        value: {
          writeText: async (text) => {
            window.copiedReading = text
          },
        },
      })
    })
    await el('[data-action=copy]').click()
    const copied = await page.evaluate(() => window.copiedReading)
    assert.match(copied, /金牛座/)
    assert.match(copied, /手动密钥/)
    assert.doesNotMatch(copied, /这是私人的追问|-demo-/)
    await page.evaluate(() => Object.defineProperty(navigator, 'clipboard', { value: null }))
    await el('[data-action=copy]').click()
    await el('.copy-text').waitFor()
    assert.equal(await el('.copy-text').inputValue(), copied)
    await page.keyboard.press('Escape')
    await el('dialog').waitFor({ state: 'hidden' })
    await open()
    await remember.check()
    await save()
    assert.equal((await settings()).choices[1].source, 'remember')
    await open()
    await el('#key-reset').click()
    assert.match(await el('#key-note').innerText(), /保存后移除/)
    await el('#key-reset').click()
    assert(await remember.isChecked())
    await el('#key-reset').click()
    await provider('openai')
    await el('#key-reset').click()
    await test('新设置尚未保存')
    await save()
    assert.deepEqual(
      (await settings()).choices.map((p) => p.source),
      ['environment', null, 'environment'],
    )
    await el('[data-action=generate]').click()
    await el('.insight').nth(1).waitFor()
    assert.match(await el('.insight').last().innerText(), /自动密钥/)
    await page.reload()
    await el('.insight').nth(1).waitFor()
    assert.equal(await el('[data-action=generate]').count(), 0)
    assert.match(await el('.question').innerText(), /这是私人的追问/)
    await page.getByRole('link', { name: '星座运势', exact: true }).click()
    await el('.zodiac').last().waitFor()
  } finally {
    await second.close()
  }
  console.log(
    engine,
    '✓ stale tab guard, account changes, cache reuse, clipboard fallback, reset to automatic',
  )
}

async function otherPaths(page, engine) {
  const el = (q) => page.locator(q)
  const click = (q) => el(q).click()
  const goto = async (path) => {
    await page.goto(path)
    await el('#nav a').first().waitFor()
  }
  const date = async (day) => {
    await click('[data-action=pick-date]')
    await el('#reading-date').fill(day)
    await click('#date-form button.primary')
    await el('dialog').waitFor({ state: 'hidden' })
  }
  await page.setViewportSize({ width: 320, height: 700 })
  await goto('/')
  await click('[data-period=day]')
  await date('2000-01-01')
  assert(await el('[data-action=prev]').isDisabled())
  await date('2099-12-31')
  assert(await el('[data-action=next]').isDisabled())
  await click('[data-period=week]')
  assert.match(await el('.date-button').innerText(), /2100年1月3日/)
  assert(await el('[data-action=next]').isDisabled())
  assert(await el('.date-select').evaluate((e) => e.getBoundingClientRect().width <= innerWidth))
  await date('2000-01-03')
  await click('[data-action=prev]')
  assert.match(await el('.date-button').innerText(), /1999年12月27日.*2000年1月2日/)
  assert(await el('[data-action=prev]').isDisabled())
  await date('2099-12-27')
  await click('[data-action=next]')
  assert.match(await el('.date-button').innerText(), /2099年12月28日.*2100年1月3日/)
  assert(await el('[data-action=next]').isDisabled())
  await click('.return-today')
  await click('[data-period=day]')
  await click('[data-sign=scorpio]')
  await el('.report-top').waitFor()
  await click('[data-sign-go=personality]')
  await el('.small-label').filter({ hasText: '天蝎座 · 性格解析' }).waitFor()
  await click('[data-sign-go=match]')
  await el('.pair-wrap').waitFor()
  assert.match(await el('.pair-choice').first().innerText(), /天蝎座/)
  await click('[data-choose="1"]')
  await click('[data-select=scorpio]')
  await click('[data-action=pair]')
  await el('.portrait-list').waitFor()
  assert.equal(await el('.portrait-list article').count(), 1)
  await click('[data-action=generate]')
  await el('.insight').waitFor()
  await click('[data-suggest="0"]')
  await click('.send')
  await el('.answer').waitFor()
  const oldurl = page.url()
  await page.goBack()
  await el('.pair-wrap').waitFor()
  assert.match(await el('.pair-choice').last().innerText(), /天蝎座/)
  await page.goForward()
  await el('.answer').waitFor()
  assert.equal(page.url(), oldurl)
  await page.getByRole('link', { name: '星座图鉴' }).click()
  await click('.birthday-link')
  await el('#birth-month').selectOption('12')
  await el('#birth-day').selectOption('31')
  assert.match(await el('#birth-result').innerText(), /摩羯座/)
  await click('#birth-form .primary')
  await el('.small-label').filter({ hasText: '摩羯座 · 性格解析' }).waitFor()
  await click('[data-action=generate]')
  await el('.insight').waitFor()
  await click('[data-sign-go=horoscope]')
  await el('.report-time').waitFor()
  assert.match(await el('.small-label').innerText(), /摩羯座/)
  console.log(engine, '✓ year limits, long dates, same-sign pairing, atlas and browser back/forward')

  // Create an archive longer than one page and then exercise both paging directions.
  for (let day = 1; day <= 17; day++) {
    const r = await page.request.post('/api/readings', {
      data: {
        kind: 'horoscope',
        sign: 'cancer',
        period: 'day',
        date: '2022-07-' + String(day).padStart(2, '0'),
      },
    })
    assert(r.ok())
  }
  await goto('/#/history')
  await el('.history-row').first().waitFor()
  await el('#query').fill('巨蟹座 · 每日运势')
  await el('.archive-title').filter({ hasText: '17 条' }).waitFor()
  assert.equal(await el('.history-row').count(), 15)
  await click('[data-page="1"]')
  await el('.pages span').filter({ hasText: '16 – 17' }).waitFor()
  assert.equal(await el('.history-row').count(), 2)
  await click('[data-delete] >> nth=0')
  await click('dialog button.secondary')
  assert.equal(await el('.history-row').count(), 2)
  for (let i = 1; i >= 0; i--) {
    await el('[data-delete]').first().click()
    await click('#delete-confirm')
    await el('.archive-title')
      .filter({ hasText: 15 + i + ' 条' })
      .waitFor()
  }
  assert.equal(await el('.history-row').count(), 15)
  assert.equal(await el('.pages').count(), 0)
  await el('#query').fill('2022/7/15')
  await el('.archive-title').filter({ hasText: '1 条' }).waitFor()
  assert.match(await el('.history-row').innerText(), /2022年7月15日/)
  await el('.history-row a').click()
  await el('.report-top').waitFor()
  const deleted = page.url()
  await click('.report-bar a')
  await el('.history-row').first().waitFor()
  await click('[data-delete]')
  await click('#delete-confirm')
  await el('.empty').waitFor()
  await goto(deleted)
  await el('.empty').filter({ hasText: '记录暂时无法打开' }).waitFor()
  await el('.empty a').click()
  await el('.archive').waitFor()
  await page.goto('/')
  await el('.zodiac').last().waitFor()
  console.log(engine, '✓ pagination, cancellation, deleting last page, typed dates, deleted links')
  await click('#preferences')
  await click('.provider:has([value=opencode])')
  await click('#save-model')
  await el('dialog').waitFor({ state: 'hidden' })
  await click('[data-sign=libra]')
  await el('.setup-key').filter({ hasText: '填写 API 密钥' }).waitFor()
  await el('#question').fill('配置完成前也要保留的问题')
  await click('.send')
  await el('#api-key').waitFor()
  assert.equal(await el('#api-key').inputValue(), '')
  await click('.provider:has([value=openai])')
  await click('#save-model')
  await el('dialog').waitFor({ state: 'hidden' })
  await el('[data-action=generate]').waitFor()
  assert.equal(await el('#question').inputValue(), '配置完成前也要保留的问题')
  assert.equal(await el('.answer').count(), 0)
  console.log(engine, '✓ setup on first use, draft retained without auto-sending')
}

module.exports = { credentials, otherPaths }
