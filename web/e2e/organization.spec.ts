import { test, expect } from '@playwright/test'

test('opens the organization registry and filters workflow links', async ({ page }) => {
  await page.goto('/#/organization')
  await page.locator('#repository-search').fill('linux-lfs-builder')
  await expect(page.locator('main li')).toHaveCount(1)
  await expect(page.locator('main li a').last()).toHaveAttribute('href', 'https://github.com/LinuxKernelBuilder/linux-lfs-builder/actions')
  await page.locator('#repository-search').fill('missing-project-xyz')
  await expect(page.locator('main li')).toHaveCount(0)
})
