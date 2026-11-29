import {test,expect} from '@playwright/test'

test.beforeEach(async({page})=>{
  // Stable fixtures allow the empty-release and first-build states to be exercised on every commit.
  await page.route('**/api/v1/*.json',route=>{
    const name=new URL(route.request().url()).pathname.split('/').pop()
    const items=name==='versions.json'?[{version:'7.3.6',channel:'stable',latest_stable:true,eol:false,date:'2026-11-23',url:'https://www.kernel.org/'}]:[]
    return route.fulfill({json:{items,generated_at:'2026-11-29T00:00:00Z',source:'fixture'}})
  })
})
test('shares an exact build and preserves all seven issue form fields',async({page})=>{
  await page.goto('/#/build')
  await page.locator('#build-channel').selectOption('exact')
  await page.locator('#build-version').fill('6.12.30')
  await page.locator('#build-arch').selectOption('arm64')
  await page.locator('#build-profile').selectOption('minimal')
  await page.locator('#build-compiler').selectOption('clang')
  await page.locator('#build-cache').selectOption('false')
  const link=page.locator('main a[href*="template=kernel-build"]')
  const url=new URL(await link.getAttribute('href')||'')
  expect(Object.fromEntries(url.searchParams)).toMatchObject({channel:'exact',version:'6.12.30',arch:'arm64',profile:'minimal',compiler:'clang',cache:'false'})
  await page.locator('#build-version').fill('6.12-rcX')
  await expect(link).toHaveCount(0)
})
test('checks a local digest without uploading the file',async({page})=>{
  let posted=false
  page.on('request',req=>{if(req.method()==='POST')posted=true})
  await page.goto('/#/security')
  await page.locator('input[type=file]').first().setInputFiles({name:'example.deb',mimeType:'application/octet-stream',buffer:Buffer.from('abc')})
  await expect(page.locator('main')).toContainText('ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')
  expect(posted).toBe(false)
})
test('shows upstream separately from an empty release catalog and checks local versions',async({page})=>{
  await page.goto('/')
  await expect(page.locator('.hero h2')).toHaveText('Linux 7.3.6')
  await expect(page.locator('.delivery')).toContainText('等待首次发布')
  await page.goto('/#/releases')
  await page.getByPlaceholder('6.12.119-arm64').fill('7.3.5')
  await expect(page.getByRole('status')).toContainText('上游有更新')
})
test('mobile navigation, language and theme remain usable across reload',async({page})=>{
  await page.setViewportSize({width:390,height:844})
  await page.goto('/')
  await page.getByRole('button',{name:'导航',exact:true}).click()
  await page.getByRole('link',{name:'构建监控',exact:true}).click()
  await expect(page.locator('main h1')).toHaveText('构建监控')
  await page.getByRole('button',{name:'EN',exact:true}).click()
  await page.getByRole('button',{name:/Theme/}).click()
  await page.reload()
  await expect(page.locator('html')).toHaveAttribute('lang','en')
  await expect(page.locator('main h1')).toHaveText('Build monitor')
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
})

test('filters observed lab results without counting skipped checks as passes',async({page})=>{
  await page.route('**/api/v1/lab.json',route=>route.fulfill({json:{items:[
    {suite:'fixture',name:'Boot',status:'PASS',arch:'amd64',url:'https://github.com/'},
    {suite:'fixture',name:'KVM',status:'SKIP',arch:'arm64',detail:'No device',url:'https://github.com/'},
    {suite:'fixture',name:'Disk',status:'ERROR',arch:'amd64',url:'https://github.com/'}
  ]}}))
  await page.goto('/#/lab')
  await expect(page.locator('.metrics')).toContainText('50.0%')
  await page.getByLabel('结果').selectOption('SKIP')
  await expect(page.locator('.lab-entry')).toHaveCount(1)
  await page.locator('.lab-entry summary').click()
  await expect(page.locator('.lab-entry')).toContainText('No device')
})

test('uses a verified OpenWrt device and prevents conflicting performance features',async({page})=>{
  await page.goto('/#/openwrt')
  const command=page.locator('textarea')
  await expect(command).toHaveValue(/-f target=x86\/64 -f device=generic/)
  await page.getByLabel(/固件类型|Firmware edition/).selectOption('performance')
  await page.getByLabel('sqm',{exact:true}).check()
  await expect(command).toHaveCount(0)
  await page.getByLabel('sqm',{exact:true}).uncheck()
  await page.getByLabel('Target / Subtarget').selectOption('mediatek/filogic')
  await page.locator('input[type=search]').fill('ax6000')
  await expect(command).toHaveValue(/-f target=mediatek\/filogic -f device=[a-z0-9_-]*ax6000/)
})

test('offers only architectures and hardware valid for the chosen distribution',async({page})=>{
  await page.goto('/#/platforms')
  await page.getByRole('combobox',{name:/^(发行版|Distribution)$/}).selectOption('deepin-23')
  await expect(page.locator('textarea')).toHaveValue(/-f architecture=amd64/)
  await page.getByRole('combobox',{name:/^(硬件配置|Hardware profile)$/}).selectOption('hygon')
  await expect(page.locator('textarea')).toHaveValue(/-f hardware=hygon/)
  await page.getByRole('combobox',{name:/^(操作|Operation)$/}).selectOption('formats')
  await page.getByRole('combobox',{name:/^(格式|Format)$/}).selectOption('pacman')
  await page.getByPlaceholder('kernel-v7.3.6-r1079').fill('kernel-v7.3.6-r1079')
  await expect(page.locator('textarea')).toHaveValue(/formats.yml.*-f architecture=amd64.*-f format=pacman/)
})

test('links measured runner usage to its source and filters workflows',async({page})=>{
  await page.route('**/api/v1/actions-analytics.json',route=>route.fulfill({json:{items:[{
    generated_at:'2026-11-29T10:00:00Z',window_start:'2026-11-29T09:00:00Z',source:'https://github.com/test/test/actions/runs/100',
    runs:2,completed:2,success:1,runner_seconds:120,average_first_runner_wait_seconds:12,average_execution_seconds:60,wait_samples:2,duration_samples:2,
    retry_success:0,retry_samples:0,requests:0,duplicate_requests:0,live_artifacts:1,artifact_bytes:1000,expiring_7days:0,queue:[],
    workflows:[{path:'.github/workflows/build.yml',family:'Kernel',runs:1,failed:0,runner_seconds:80},
               {path:'.github/workflows/pages.yml',family:'Distribution',runs:1,failed:1,runner_seconds:40}]
  }]}}))
  await page.goto('/#/analytics')
  await expect(page.locator('main')).toContainText('50.0%')
  await page.locator('main select').selectOption('Kernel')
  await expect(page.locator('tbody tr')).toHaveCount(1)
  await expect(page.getByRole('link',{name:'build.yml'})).toHaveAttribute('href',/actions\/workflows\/build\.yml$/)
})

test('shows signed OpenWrt feeds and firmware for the selected release and device', async ({page})=>{
  const releases=['25.12.6','24.10.8'].map(version=>({
    tag:'openwrt-v'+version+'-r10',version,target:'x86/64',device:'generic',edition:'standard',
    evidence:'https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/10',
  }))
  const feeds=releases.map(r=>({...r,tag:'openwrt-feed-v'+r.version+'-r11',format:r.version==='25.12.6'?'apk':'ipk'}))
  await page.route('**/api/v1/openwrt-releases.json',route=>route.fulfill({json:{items:releases}}))
  await page.route('**/api/v1/openwrt-feeds.json',route=>route.fulfill({json:{items:feeds}}))
  await page.goto('/#/openwrt')
  await expect(page.getByRole('link',{name:/APK ·/})).toHaveAttribute('href',/25\.12\.6-r11\/packages\.adb$/)
  await expect(page.getByRole('link',{name:/openwrt-v25\.12/})).toBeVisible()
  await page.getByRole('combobox',{name:'OpenWrt',exact:true}).selectOption('24.10.8')
  await expect(page.getByRole('link',{name:/IPK ·/})).toHaveAttribute('href',/24\.10\.8-r11\/Packages\.gz$/)
  await expect(page.getByRole('link',{name:/openwrt-v25\.12/})).toHaveCount(0)
  await page.getByLabel('Target / Subtarget').selectOption('mediatek/filogic')
  await expect(page.getByRole('link',{name:/IPK ·/})).toHaveCount(0)
})

test('downloads the selected vendor config with the published checksum',async({page,request})=>{
  await page.goto('/#/platforms')
  await page.getByRole('combobox',{name:/^(发行版|Distribution)$/}).selectOption('deepin-25')
  await page.getByRole('combobox',{name:/^(处理器架构|Architecture)$/}).selectOption('arm64')
  const link=page.getByRole('link',{name:/下载厂商配置|Download vendor config/})
  await expect(link).toHaveAttribute('download','deepin-25-arm64.config')
  const url=await link.evaluate((element:HTMLAnchorElement)=>element.href)
  const result=await request.get(url)
  expect(result.ok()).toBeTruthy()
  const {createHash}=await import('node:crypto')
  const digest=createHash('sha256').update(await result.body()).digest('hex')
  await expect(page.locator('main')).toContainText(digest)
})
