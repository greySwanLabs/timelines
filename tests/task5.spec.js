import { test, expect } from '@playwright/test';
import fs from 'node:fs';

const EXTRA = JSON.parse(fs.readFileSync('data/extra-story-links.json', 'utf8'));

async function watch(page) {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.route('https://www.googletagmanager.com/**', route => route.fulfill({ contentType: 'application/javascript', body: '' }));
  return errors;
}

test('5a: all 20 required story links appear on their event pages', async ({ page, request }) => {
  for (const [ev, urls] of Object.entries(EXTRA)) {
    const res = await request.get(`/${ev}/`);
    expect(res.ok()).toBeTruthy();
    const html = await res.text();
    for (const u of urls) expect(html, `${ev} should link ${u}`).toContain(`href="${u}"`);
  }
  const firstEv = Object.keys(EXTRA)[0];
  const errs = await watch(page);
  await page.goto(`/${firstEv}/`);
  await expect(page.locator('.lead-story a.story').first()).toBeVisible();
  expect(errs).toEqual([]);
});

test('5b: timeline filters include Unclear and add up to 210', async ({ page }) => {
  await watch(page);
  await page.goto('/timeline/');
  const counts = await page.locator('.chip input').evaluateAll(inputs => inputs.map(i => ({ v: i.value, n: Number(i.parentElement.querySelector('b').textContent) })));
  const all = counts.find(c => c.v === '');
  expect(all.n).toBe(210);
  const rest = counts.filter(c => c.v !== '');
  expect(rest.map(c => c.v)).toContain('unclear');
  expect(rest.reduce((s, c) => s + c.n, 0)).toBe(210);
  await page.locator('input[name="india"][value="unclear"]').check();
  await expect(page.locator('.row:visible')).toHaveCount(1);
  await expect(page.locator('.row:visible h3')).toContainText('Black Death');
});

test('5c: more steps label switches to Show fewer steps when open (mouse and keyboard)', async ({ page }) => {
  await page.goto('/path/cotton/');
  const more = page.locator('.more').first();
  await expect(more.locator('.more-closed')).toBeVisible();
  await expect(more.locator('.more-open')).toBeHidden();
  await more.locator('summary').click();
  await expect(more.locator('.more-open')).toBeVisible();
  await expect(more.locator('.more-closed')).toBeHidden();
  await expect(more.locator('.more-open')).toHaveText('Show fewer steps');
  await more.locator('summary').focus();
  await page.keyboard.press('Enter');
  await expect(more.locator('.more-closed')).toBeVisible();
});

test('5d: timeline is compact, periods show counts, links and filters open right sections', async ({ page }) => {
  const errs = await watch(page);
  for (const vp of [{ width: 1280, height: 800 }, { width: 375, height: 667 }]) {
    await page.setViewportSize(vp);
    await page.goto('/timeline/');
    const eras = page.locator('details.era');
    expect(await eras.count()).toBe(8);
    await expect(eras.nth(0)).toHaveAttribute('open', '');
    for (let i = 1; i < 8; i++) await expect(eras.nth(i)).not.toHaveAttribute('open');
    // event counts beside period names match row counts
    for (let i = 0; i < 8; i++) {
      const rc = await eras.nth(i).locator('.row').count();
      await expect(eras.nth(i).locator('.era-count')).toHaveText(`${rc} event${rc === 1 ? '' : 's'}`);
    }
    // closed events remain in HTML DOM
    expect(await page.locator('.row').count()).toBe(210);
    const height = await page.evaluate(() => document.documentElement.scrollHeight);
    expect(height).toBeLessThan(20000);
  }
  // Open all button
  await page.getByRole('button', { name: 'Open all' }).click();
  for (let i = 0; i < 8; i++) await expect(page.locator('details.era').nth(i)).toHaveAttribute('open', '');
  await page.goto('/timeline/');
  // Period link opens that section
  await page.locator('.jump a[href="#1991-to-2007"]').click();
  await expect(page.locator('details.era[id="1991-to-2007"]')).toHaveAttribute('open', '');
  // Deep link with hash to closed period on fresh load
  await page.goto('/timeline/#2008-to-now');
  await expect(page.locator('details.era[id="2008-to-now"]')).toHaveAttribute('open', '');
  // Deep link to an event row inside a closed period
  const deepRow = page.locator('[id="1973-arab-producers-cut-oil-supplies"]');
  if (await deepRow.count()) {
    await page.goto('/timeline/#1973-arab-producers-cut-oil-supplies');
    const openAncestor = await deepRow.evaluate(el => el.closest('details.era').open);
    expect(openAncestor).toBeTruthy();
  }
  // Keyboard on summary toggles open/close
  await page.goto('http://127.0.0.1:4173/timeline/');
  const secondSummary = page.locator('details.era > summary').nth(1);
  await secondSummary.focus();
  const beforeOpen = await page.locator('details.era').nth(1).evaluate(d => d.open);
  await page.keyboard.press('Enter');
  expect(await page.locator('details.era').nth(1).evaluate(d => d.open)).toBe(!beforeOpen);
  // Using a filter opens every period that has a match
  await page.goto('/timeline/');
  await page.getByRole('searchbox').fill('cotton');
  const states = await page.locator('details.era').evaluateAll(list => list.map(d => ({ open: d.open, hidden: d.hidden, visibleRows: [...d.querySelectorAll('.row')].filter(r => !r.hidden).length })));
  for (const s of states) {
    if (!s.hidden && s.visibleRows > 0) expect(s.open).toBeTruthy();
  }
  expect(errs).toEqual([]);
});

test('5e: phone period bar fades right edge and keeps current period in view', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });
  await watch(page);
  await page.goto('/timeline/');
  const lastLink = page.locator('.jump a').last();
  await lastLink.click();
  await page.waitForFunction(() => {
    const a = document.querySelector('.jump a:last-child');
    const w = a.closest('.wrap');
    const r = a.getBoundingClientRect(), wr = w.getBoundingClientRect();
    return r.left >= wr.left - 4 && r.right <= wr.right + 4 && a.getAttribute('aria-current') === 'location';
  }, null, { timeout: 5000 });
  const metrics = await lastLink.evaluate(a => {
    const wrap = a.closest('.wrap');
    const r = a.getBoundingClientRect(), w = wrap.getBoundingClientRect();
    const after = getComputedStyle(wrap.parentElement, '::after');
    return { left: r.left, right: r.right, wLeft: w.left, wRight: w.right, fade: after.backgroundImage, current: a.getAttribute('aria-current') };
  });
  expect(metrics.left).toBeGreaterThanOrEqual(metrics.wLeft - 4);
  expect(metrics.right).toBeLessThanOrEqual(metrics.wRight + 4);
  expect(metrics.fade).toContain('gradient');
  expect(metrics.current).toBe('location');
});

test('5f and 5g: structured data valid and Ask line present on pages with stories', async ({ request }) => {
  for (const [ev, urls] of Object.entries(EXTRA)) {
    const html = await (await request.get(`/${ev}/`)).text();
    const scripts = [...html.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)].map(m => JSON.parse(m[1]));
    const types = scripts.map(s => s['@type']);
    expect(types).toContain('Article');
    expect(types).toContain('BreadcrumbList');
    expect(types).not.toContain('Event');
    for (const s of scripts) expect(s.datePublished).toBeUndefined();
    const askMatch = html.match(/<p><a href="(https:\/\/ask\.thebizdom\.in\/\?q=[^"]+)">Ask about this event<\/a><\/p>/);
    expect(askMatch, `${ev} Ask line`).toBeTruthy();
    const q = decodeURIComponent(askMatch[1].split('?q=')[1]);
    expect(q.startsWith('What does theBizdom say about ') && q.endsWith('?')).toBeTruthy();
  }
  const pwHtml = await (await request.get('/path/cotton/')).text();
  const pwJson = [...pwHtml.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)].map(m => JSON.parse(m[1]));
  expect(pwJson.some(s => s['@type'] === 'ItemList' && Array.isArray(s.itemListElement) && s.itemListElement.length > 0)).toBeTruthy();
});

test('Task 7: numbers pathway links to its collection, others do not', async ({ page, request }) => {
  const sitemap = await (await request.get('/sitemap.xml')).text();
  const pathUrls = (sitemap.match(/https:\/\/timelines\.thebizdom\.in\/path\/[a-z-]+\//g) || []);
  expect(pathUrls.length).toBe(17);
  for (const u of pathUrls) {
    const html = await (await request.get(new URL(u).pathname)).text();
    const hasCol = html.includes('href="https://www.thebizdom.in/collections/computing-and-the-digital-turn/"');
    expect(hasCol, u).toBe(u.includes('/path/numbers/'));
  }
  await page.setViewportSize({ width: 375, height: 667 });
  await page.goto('/path/numbers/');
  const link = page.locator('a[href="https://www.thebizdom.in/collections/computing-and-the-digital-turn/"]');
  await expect(link).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
});

test('Task 9: matching pathways link back to their Play order rounds', async ({ request }) => {
  const mapping = JSON.parse(fs.readFileSync('data/order-round-links.json', 'utf8'));
  const sitemap = await (await request.get('/sitemap.xml')).text();
  const pathUrls = (sitemap.match(/https:\/\/timelines\.thebizdom\.in\/path\/[a-z-]+\//g) || []);
  const seenRoundUrls = new Set();
  for (const u of pathUrls) {
    const slug = new URL(u).pathname.split('/').filter(Boolean).pop();
    const html = await (await request.get(new URL(u).pathname)).text();
    if (mapping[slug]) {
      for (const item of mapping[slug]) {
        expect(html, `${slug} links ${item.id}`).toContain(`href="${item.url}"`);
        seenRoundUrls.add(item.url);
      }
    } else {
      expect(html, `${slug} should not link order rounds`).not.toContain('class="path-order-links"');
    }
  }
  expect(seenRoundUrls.size).toBe(23);
});
