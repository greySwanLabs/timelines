import { test, expect } from '@playwright/test';
import fs from 'node:fs';

fs.mkdirSync('.verification', { recursive: true });

async function watch(page) {
  const errors = [];
  const missing = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  page.on('response', response => { if (response.status() === 404) missing.push(response.url()); });
  await page.route('https://www.googletagmanager.com/**', route => route.fulfill({ contentType: 'application/javascript', body: '' }));
  return { errors, missing };
}

async function noOverflow(page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
}

test('home, pathways and primary navigation work', async ({ page }) => {
  const log = await watch(page);
  await page.goto('/');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('History as a pathway');
  await noOverflow(page);
  await page.screenshot({ path: '.verification/home-desktop.png', fullPage: true });
  await page.getByRole('link', { name: 'Choose a pathway' }).click();
  await expect(page).toHaveURL(/\/pathways\/$/);
  await expect(page.locator('.index > div')).toHaveCount(17);
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Timeline', exact: true }).click();
  await expect(page).toHaveURL(/\/timeline\/$/);
  await page.getByRole('link', { name: 'How we check', exact: true }).first().click();
  await expect(page).toHaveURL(/\/how-we-check\/$/);
  expect(log.errors).toEqual([]); expect(log.missing).toEqual([]);
});

test('pathway map, details and copy link work', async ({ page, context }) => {
  const log = await watch(page);
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await page.goto('/path/cotton/');
  await expect(page.getByRole('heading', { level: 1 })).toContainText('selling cloth');
  await page.locator('.map a').nth(1).click();
  await expect(page).toHaveURL(/#s2$/);
  const more = page.locator('.more').first();
  await more.locator('summary').click();
  await expect(more).toHaveAttribute('open', '');
  await page.getByRole('button', { name: 'Copy link' }).click();
  await expect(page.getByRole('button', { name: 'Link copied' })).toBeVisible();
  await page.screenshot({ path: '.verification/pathway-desktop.png', fullPage: false });
  expect(log.errors).toEqual([]); expect(log.missing).toEqual([]);
});

test('timeline search, filters, counts and empty state work', async ({ page }) => {
  const log = await watch(page);
  await page.goto('/timeline/');
  await page.getByRole('searchbox').fill('cotton');
  await expect(page.locator('.count')).toContainText(/events?$/);
  expect(await page.locator('.row:visible').count()).toBeGreaterThan(0);
  await page.locator('input[name="india"][value="lost"]').check();
  await expect(page).toHaveURL(/india=lost/);
  await page.getByRole('searchbox').fill('no-such-event-928374');
  await expect(page.locator('.count')).toHaveText('No event matches. Clear a filter to see more.');
  await expect(page.locator('.row:visible')).toHaveCount(0);
  await page.getByRole('searchbox').fill('cotton');
  await page.locator('input[name="india"][value=""]').check();
  await page.locator('.more:visible').first().locator('summary').click();
  await expect(page.locator('.more:visible').first()).toHaveAttribute('open', '');
  expect(log.errors).toEqual([]); expect(log.missing).toEqual([]);
});

test('event evidence and theBizdom click analytics work', async ({ page }) => {
  const log = await watch(page);
  await page.addInitScript(() => { window.analyticsEvents = []; window.gtag = (...args) => window.analyticsEvents.push(args); });
  await page.goto('/1861-american-civil-war-cuts-off/');
  await expect(page.locator('.spine > li')).toHaveCount(4);
  await expect(page.locator('.key li')).toHaveCount(4);
  await page.evaluate(() => { window.analyticsEvents = []; window.gtag = (...args) => window.analyticsEvents.push(args); });
  const story = page.locator('.lead-story a.story');
  await story.evaluate(link => link.addEventListener('click', event => event.preventDefault()));
  await story.click();
  const events = await page.evaluate(() => window.analyticsEvents);
  expect(events.some(args => args[0] === 'event' && args[1] === 'outbound_click' && args[2].link_domain === 'thebizdom.in')).toBeTruthy();
  await page.screenshot({ path: '.verification/event-desktop.png', fullPage: true });
  expect(log.errors).toEqual([]); expect(log.missing).toEqual([]);
});

test('mobile home, pathway and event stay within the viewport', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  const log = await watch(page);
  for (const [name, path] of [['home', '/'], ['pathway', '/path/cotton/'], ['event', '/1861-american-civil-war-cuts-off/']]) {
    await page.goto(path); await noOverflow(page);
    await page.screenshot({ path: `.verification/${name}-mobile.png`, fullPage: true });
  }
  await page.goto('/');
  await page.locator('.menu summary').click();
  await expect(page.locator('.menu a').first()).toBeVisible();
  expect(log.errors).toEqual([]); expect(log.missing).toEqual([]);
});

test('content and navigation work without JavaScript', async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  await page.goto('http://127.0.0.1:4173/timeline/');
  await expect(page.locator('.filters')).toBeHidden();
  await expect(page.locator('.row')).not.toHaveCount(0);
  await page.getByRole('link', { name: 'Pathways', exact: true }).first().click();
  await expect(page).toHaveURL(/\/pathways\/$/);
  await context.close();
});

test('every generated page and local asset responds successfully', async ({ request }) => {
  const sitemap = await request.get('/sitemap.xml');
  expect(sitemap.ok()).toBeTruthy();
  const urls = (await sitemap.text()).match(/https:\/\/timelines\.thebizdom\.in[^<]+/g) || [];
  expect(urls).toHaveLength(234);
  for (const url of urls) {
    const path = new URL(url).pathname;
    const response = await request.get(path);
    expect(response.status(), path).toBe(200);
    const body = await response.text();
    expect(body, path).toContain('<title>');
    for (const asset of body.matchAll(/(?:href|src)="(\/(?:static\/)[^"]+)"/g)) {
      const assetResponse = await request.get(asset[1]);
      expect(assetResponse.status(), asset[1]).toBe(200);
    }
  }
});
