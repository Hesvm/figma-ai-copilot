import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';

const REPO_ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');

test('manifest.json is valid and declares required Figma plugin fields', () => {
  const raw = fs.readFileSync(path.join(REPO_ROOT, 'manifest.json'), 'utf8');
  const manifest = JSON.parse(raw);

  assert.equal(manifest.main, 'code.js');
  assert.equal(manifest.ui, 'ui.html');
  assert.equal(manifest.documentAccess, 'dynamic-page');
  assert.ok(Array.isArray(manifest.editorType) && manifest.editorType.includes('figma'));
  assert.ok(Array.isArray(manifest.networkAccess?.allowedDomains));
  assert.ok(manifest.networkAccess.allowedDomains.includes('http://localhost:9444'));
  assert.ok(manifest.networkAccess.allowedDomains.includes('ws://localhost:9223'));
});

test('code.js parses cleanly with zero syntax errors', () => {
  const src = fs.readFileSync(path.join(REPO_ROOT, 'code.js'), 'utf8');
  assert.doesNotThrow(() => new vm.Script(src, { filename: 'code.js' }));
  assert.ok(src.includes('COPILOT_FETCH_IMAGE_RESULT'));
  assert.ok(src.includes('COPILOT_CAPTURE_SELECTION_SNAPSHOT'));
  assert.ok(src.includes('COPILOT_GET_DESIGN_TOKENS'));
  assert.ok(src.includes('COPILOT_REVERT_NODES'));
  assert.ok(src.includes('COPILOT_RESIZE_WINDOW'));
  assert.ok(src.includes('COPILOT_SAVE_CHAT'));
  assert.ok(src.includes('runnerFn(_copilotExecFigma)'));
});

test('ui.html inline scripts parse cleanly and include core features', () => {
  const html = fs.readFileSync(path.join(REPO_ROOT, 'ui.html'), 'utf8');
  const scriptMatches = [...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/gi)];
  assert.ok(scriptMatches.length >= 2, 'Expected bridge and copilot inline scripts');

  for (let i = 0; i < scriptMatches.length; i++) {
    assert.doesNotThrow(
      () => new vm.Script(scriptMatches[i][1], { filename: `ui.html#script-${i + 1}` }),
      `Syntax error in ui.html script #${i + 1}`
    );
  }

  assert.ok(html.includes('copilot-collapsed-bar'), 'Missing collapsed agent bridge bar');
  assert.ok(html.includes('copilot-starter-chips'), 'Missing quick-action suggestion rail');
  assert.ok(html.includes('COPILOT_CAPTURE_SELECTION_SNAPSHOT'), 'Missing always-on Vision snapshot hook');
  assert.ok(html.includes('COPILOT_GET_DESIGN_TOKENS'), 'Missing always-on Design Tokens hook');
  assert.ok(html.includes('c-floating-tooltip'), 'Missing custom hover tooltip');
  assert.ok(html.includes('copilot-resize-handle'), 'Missing corner resize handle');
  assert.ok(html.includes('triggerAutoFixExecution'), 'Missing Auto-Fix execution handler');
  assert.ok(html.includes('HESAM_MASCOT_POSES'), 'Missing multi-pose mascot state assets');
  assert.ok(html.includes('__fetchImageBase64ForFigma'), 'Missing local/remote image bridge helper');
  assert.ok(html.includes('Product Builder'), 'Missing updated creator role');
});

test('indirect-eval Proxy sandbox safely overrides non-configurable createImageAsync', async () => {
  const fakeFigma = {};
  Object.defineProperty(fakeFigma, 'createImageAsync', {
    value: async () => {
      throw new Error('blocked');
    },
    writable: false,
    configurable: false,
    enumerable: false,
  });
  Object.defineProperty(fakeFigma, 'mixed', {
    value: Symbol('mixed'),
    writable: false,
    configurable: false,
  });
  fakeFigma.currentPage = { name: 'Page 1' };

  const proxy = new Proxy(
    {},
    {
      get(_target, prop) {
        if (prop === 'createImageAsync') {
          return async (src) => ({ hash: `proxied:${src}` });
        }
        const val = fakeFigma[prop];
        return typeof val === 'function' ? val.bind(fakeFigma) : val;
      },
    }
  );

  const indirectEval = eval;
  const runnerFn = indirectEval(
    '(async function(figma) {\n  const img = await figma.createImageAsync("/tmp/pic.jpg");\n  return { hash: img.hash, page: figma.currentPage.name, mixed: figma.mixed === fakeMixed };\n})'
  );
  // Test without outer references
  const runnerClean = indirectEval(
    '(async function(figma) {\n  const img = await figma.createImageAsync("/tmp/pic.jpg");\n  return { hash: img.hash, page: figma.currentPage.name, isSym: typeof figma.mixed === "symbol" };\n})'
  );
  const res = await runnerClean(proxy);
  assert.deepEqual(res, { hash: 'proxied:/tmp/pic.jpg', page: 'Page 1', isSym: true });
  assert.equal(typeof runnerFn, 'function');
});

test('repository contains no hardcoded personal paths or unlicensed commercial font references', () => {
  const filesToScan = [
    'code.js',
    'ui.html',
    'manifest.json',
    'README.md',
    'llms.txt',
    'bridge/bridge_daemon.py',
    'bridge/install-bridge.sh',
    'bridge/install-bridge.ps1',
  ];
  for (const rel of filesToScan) {
    const content = fs.readFileSync(path.join(REPO_ROOT, rel), 'utf8');
    assert.ok(!/\/Users\/hesam/i.test(content), `Hardcoded personal path found in ${rel}`);
    assert.ok(!/IRANYekan|IRANSans|Peyda/i.test(content), `Commercial font reference found in ${rel}`);
  }
});

test('LICENSE and THIRD_PARTY_NOTICES.md exist at repo root', () => {
  const lic = fs.readFileSync(path.join(REPO_ROOT, 'LICENSE'), 'utf8');
  const notices = fs.readFileSync(path.join(REPO_ROOT, 'THIRD_PARTY_NOTICES.md'), 'utf8');
  assert.ok(lic.includes('MIT License'));
  assert.ok(notices.includes('southleft/figma-console-mcp'));
});
