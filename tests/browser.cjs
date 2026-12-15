// Requires Node >=20, Playwright and its browser binary, all outside the app runtime.
// Runs the real frontend and SQLite code in isolation without using keys or paid APIs.
const assert = require('node:assert/strict')
const path = require('node:path')
const fs = require('node:fs')
const { spawn } = require('node:child_process')
const { once } = require('node:events')
const readline = require('node:readline')
const engine = process.argv[2] || 'chromium'
const target = require('playwright')[engine]
const root = path.resolve(__dirname, '..')
const screenshots = process.env.XINGYU_SCREENSHOTS
if (screenshots) fs.mkdirSync(screenshots, { recursive: true })

async function exercise(page) {
  const errors = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('request', (req) => {
    if (!req.url().startsWith('http://127.0.0.1:'))
      errors.push('Unexpected external request: ' + req.url())
  })
  page.setDefaultTimeout(8500)
  const loc = (q) => page.locator(q)
  const button = (name) => page.getByRole('button', { name, exact: true })
  const link = (name) => page.getByRole('link', { name, exact: true })
  const click = (q) => loc(q).click()
  const text = (q) => loc(q).innerText()
  const ready = async () => {
    await page.evaluate(async () => {
      await document.fonts.ready
      await Promise.all([...document.images].map((img) => img.decode()))
    })
  }
  const screenshot = async (name, fullPage = false) => {
    if (screenshots) {
      await ready()
      await page.screenshot({
        path: path.join(screenshots, engine + '-' + name + '.png'),
        animations: 'disabled',
        fullPage,
      })
    }
  }
  const noOverflow = async (label) => {
    const dimensions = await page.evaluate(() => [
      document.documentElement.scrollWidth,
      document.documentElement.clientWidth,
    ])
    assert(dimensions[0] <= dimensions[1] + 1, label + ' causes overflow ' + dimensions.join('/'))
  }
  const width = async (w, h = 855) => page.setViewportSize({ width: w, height: h })
  const home = async () => {
    await link('星座运势').click()
    await loc('.zodiac-section').waitFor()
  }
  await page.goto('/')
  await loc('.zodiac-section').waitFor()
  await ready()
  assert.equal(await loc('.zodiac').count(), 12)
  const today = await loc('.date-button').textContent()
  for (const w of [
    320, 360, 370, 390, 430, 521, 710, 711, 768, 820, 1024, 1080, 1081, 1190, 1280, 1440, 1700,
  ]) {
    await width(w, w === 1280 ? 720 : 920)
    await ready()
    await noOverflow('home@' + w)
    const bad = await loc('.zodiac').evaluateAll((items) =>
      items
        .filter((el) => {
          const img = el.querySelector('img')
          const a = el.getBoundingClientRect(),
            d = el.querySelector('.zodiac-dates').getBoundingClientRect()
          return (
            !img.complete ||
            !img.naturalWidth ||
            d.left < a.left ||
            d.right > a.right ||
            d.bottom > a.bottom
          )
        })
        .map((el) => el.dataset.sign),
    )
    assert.deepEqual(bad, [], 'artwork or dates @' + w)
    if ([390, 1280, 1440].includes(w)) await screenshot('home-' + w, w !== 1280)
  }
  console.log(engine, '✓ home, artwork, 17 widths')
  await width(390, 844)
  await click('[data-action=pick-date]')
  await loc('#reading-date').fill('2024-02-29')
  await button('查看星运').click()
  await button('下一日').click()
  assert.match(await text('.date-button'), /2024年3月1日/)
  await button('上一日').click()
  await button('每周运势').click()
  assert.match(await text('.date-button'), /2024年2月26日.*3月3日/)
  await button('每月运势').click()
  await button('下一月').click()
  assert.equal(await text('.date-button'), '2024年3月')
  await button('每日运势').click()
  await button('回到今天').click()
  assert.equal(await loc('.date-button').textContent(), today)
  await click('.birthday-link')
  await loc('#birth-month').selectOption('2')
  await loc('#birth-day').selectOption('29')
  assert.match(await text('#birth-result'), /双鱼座/)
  await button('查看星座运势').click()
  await loc('.report-top').waitFor()
  assert.match(await text('.small-label'), /双鱼座.*每日运势/)
  assert.deepEqual(await loc('.situation b').allTextContents(), ['单身', '有伴'])
  await noOverflow('day reading')
  await screenshot('day-mobile')
  if (screenshots) {
    await width(1440, 920)
    await screenshot('day-report', true)
    await width(390, 844)
  }
  await click('[data-report-period=week]')
  await loc('.small-label').filter({ hasText: '每周运势' }).waitFor()
  await button('下一周').click()
  await loc('.report-time').waitFor()
  await click('[data-report-period=month]')
  await loc('.small-label').filter({ hasText: '每月运势' }).waitFor()
  await click('.calendar-trigger')
  await loc('#reading-date').fill('2026-12-31')
  await button('查看星运').click()
  await loc('.calendar-trigger').filter({ hasText: '2026年12月' }).waitFor()
  await button('下一月').click()
  await loc('.calendar-trigger').filter({ hasText: '2027年1月' }).waitFor()
  await click('.sky summary')
  assert.equal(await loc('.planet-data div').count(), 7)
  await width(1350, 900)
  await screenshot('reading', true)
  console.log(engine, '✓ date navigation, leap year, period switching, sky')
  await click('[data-save]')
  await loc('[data-save][aria-pressed=true]').waitFor()
  await button('AI 深度解析').click()
  await button('生成深度解析').click()
  await loc('.insight').waitFor()
  await click('[data-suggest="0"]')
  assert((await loc('#question').inputValue()).includes('好感'))
  await button('发送追问').click()
  await loc('.answer').first().waitFor()
  assert.match(await text('.answer'), /之前的消息数 1/)
  const weird = '<img src=x onerror=foo> & “试试”'
  await loc('#question').fill(weird)
  await loc('#question').press('Enter')
  await loc('.answer').nth(1).waitFor()
  assert.match(await loc('.answer').last().innerText(), /之前的消息数 3/)
  assert.equal(await loc('.messages img').count(), 0)
  assert.equal(await loc('.question').last().innerText(), weird)
  await page.reload()
  await loc('.answer').nth(1).waitFor()
  assert.equal(await loc('.insight').count(), 1)
  assert.equal(await loc('[data-save]').getAttribute('aria-pressed'), 'true')
  await loc('#question').fill('引发失败')
  await button('发送追问').click()
  await loc('.service-error').waitFor()
  assert.equal(await loc('#question').inputValue(), '引发失败')
  await button('调整设置').click()
  await click('.provider:has([value=opencode])')
  assert.match(await text('#model-note'), /Go 订阅/)
  assert.equal(await loc('#model-name').inputValue(), 'deepseek-v4.1-flash')
  await click('.provider:has([value=deepseek])')
  await loc('#model-name').fill('sk-demo')
  await button('保存设置').click()
  assert.match(await text('#check-status'), /请勿粘贴密钥/)
  await button('恢复默认').click()
  await button('检查模型').click()
  await loc('#check-status').filter({ hasText: 'deepseek-flash' }).waitFor()
  await button('保存设置').click()
  await loc('.choose-model').filter({ hasText: 'DeepSeek' }).waitFor()
  assert.equal(await loc('#question').inputValue(), '引发失败')
  await loc('#question').fill('再来一次')
  await button('发送追问').click()
  await loc('.answer').nth(2).waitFor()
  await page.reload()
  await loc('.choose-model').filter({ hasText: 'DeepSeek' }).waitFor()
  assert.equal(await loc('.answer').count(), 3)
  console.log(engine, '✓ AI UI, safe rendering, editing, settings, reload')
  await link('星座配对').click()
  await width(1440, 900)
  await loc('.pair-wrap').waitFor()
  await screenshot('pair', true)
  await click('[data-choose="0"]')
  await click('[data-select=aries]')
  await click('[data-choose="1"]')
  await click('[data-select=cancer]')
  await click('[data-person="1"][data-gender=unspecified]')
  await click('[data-action=swap]')
  await width(375, 812)
  await noOverflow('pair')
  await button('查看配对解析').click()
  await loc('.portrait-list').waitFor()
  assert.match(await text('.small-label'), /巨蟹座 × 白羊座/)
  assert.equal(await loc('.portrait-list article').count(), 2)
  await screenshot('pair-reading-mobile')
  await width(1280, 820)
  await screenshot('pair-reading', true)
  await link('星座图鉴').click()
  await button('处女座 性格解析').click()
  await loc('.chapter').first().waitFor()
  assert.match(await text('.details'), /盲点/)
  await width(375, 812)
  await link('占卜记录').click()
  await loc('.history-row').first().waitFor()
  await noOverflow('history')
  await click('[data-action=toggle-filter]')
  await page.waitForFunction(() => document.querySelectorAll('.history-row').length === 1)
  assert.match(await text('.history-row'), /3 次追问/)
  await loc('#query').fill('再来一次')
  await page.waitForResponse((resp) => resp.url().includes('/history?q='))
  await click('.history-row a')
  await loc('.answer').nth(2).waitFor()
  await link('返回占卜记录').click()
  await click('[data-delete]')
  await click('#delete-confirm')
  await loc('.empty').waitFor()
  await click('[data-action=reset-history]')
  await loc('#history-kind').selectOption('personality')
  await loc('.history-text h3').filter({ hasText: '处女座' }).waitFor()
  await loc('#query').fill('不存在的星座记录')
  await loc('.empty').waitFor()
  await home()
  await button('解读原理').click()
  await loc('.about').waitFor()
  await page.keyboard.press('Escape')
  await loc('dialog').waitFor({ state: 'hidden' })
  console.log(engine, '✓ pair, atlas, archive search/favorites/delete, dialogues')
  await page.goto('/')
  await loc('.zodiac').last().waitFor()
  const extra = require('./extra_flows.cjs')
  await extra.credentials(page, engine)
  await extra.otherPaths(page, engine)
  assert.deepEqual(errors, [])
}

async function main() {
  const py = path.resolve(
    root,
    process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python',
  )
  const server = spawn(py, ['tests/ui_server.py'], {
    cwd: root,
    env: { ...process.env, PYTHONPATH: root },
    stdio: ['ignore', 'pipe', 'inherit'],
  })
  const reader = readline.createInterface({ input: server.stdout })
  let browser
  try {
    const [url] = await once(reader, 'line')
    assert.match(url, /^http:\/\/127\.0\.0\.1:\d+\/$/)
    const options = { headless: true }
    if (process.env.PLAYWRIGHT_EXECUTABLE) options.executablePath = process.env.PLAYWRIGHT_EXECUTABLE
    else if (engine === 'chromium' && fs.existsSync(target.executablePath()))
      options.executablePath = target.executablePath()
    browser = await target.launch(options)
    const context = await browser.newContext({ baseURL: url, locale: 'zh-CN', reducedMotion: 'reduce' })
    const page = await context.newPage()
    await exercise(page)
  } finally {
    if (browser) await browser.close()
    reader.close()
    if (server.exitCode === null) {
      server.kill('SIGINT')
      await once(server, 'close')
    }
  }
}
main().catch((err) => {
  console.error(err)
  process.exitCode = 1
})
