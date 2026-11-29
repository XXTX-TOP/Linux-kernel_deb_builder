import {test, expect} from '@playwright/test'

test('reads bounded runner curves and the complete series peak on the public lab page', async ({page}) => {
  const fields=['seconds','cpu_pct','memory_gib','free_disk_gib','disk_read_mib_s','disk_write_mib_s',
    'net_rx_mib_s','net_tx_mib_s','cpu_psi_pct','memory_psi_pct','io_psi_pct']
  const resource_series={fields,samples:[[1,15,3,32,0,1,4,2,0,null,0],[3,20,4,30,2,1,6,3,0,null,0]],peak:{cpu_pct:80}}
  await page.route('**/api/v1/*.json', route => route.fulfill({json:{items:
    route.request().url().endsWith('/lab.json')?[{suite:'resources',name:'resource-sampling',status:'PASS',
      arch:'amd64',version:'fixture',url:'https://github.com/',resource_series}]:[]}}))
  await page.goto('/#/lab')
  await page.locator('.lab-entry summary').click()
  const chart=page.locator('.resources')
  await expect(chart).toContainText('80.00')
  await chart.getByRole('combobox').selectOption('3')
  await expect(chart.locator('polyline')).toHaveCount(2)
  await expect(chart).toContainText('6.00')
})
