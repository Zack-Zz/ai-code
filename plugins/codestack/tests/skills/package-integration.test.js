const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { test } = require('node:test');

const repository = path.resolve(__dirname, '../../../..');
const source = path.resolve(__dirname, '../..');
const identity = 'codestack';
const skillPath = 'skills/code-standards/SKILL.md';
const references = ['data-access.md', 'frontend.md', 'java-design.md', 'java.md', 'jpa.md', 'mybatis.md', 'rust.md'];
const referenceDirectory = 'skills/code-standards/references';
const iconPath = 'assets/codestack.png';

function runTool(root, ...args) {
  const result = spawnSync('python3', ['-B', path.join(repository, 'tooling/plugin_tool.py'), '--root', root, ...args], {
    cwd: repository, encoding: 'utf8', timeout: 60000,
  });
  assert.ifError(result.error);
  assert.equal(result.signal, null, result.stderr);
  return result;
}

function succeeds(result) {
  assert.equal(result.status, 0, result.stdout + result.stderr);
  return result;
}

function withSourceFixture(callback) {
  const temporary = fs.mkdtempSync(path.join(fs.realpathSync(os.tmpdir()), 'codestack-package-'));
  try {
    const root = path.join(temporary, 'repository');
    const plugin = path.join(root, 'plugins', identity);
    fs.mkdirSync(path.dirname(plugin), { recursive: true });
    fs.cpSync(source, plugin, { recursive: true });
    fs.writeFileSync(path.join(root, 'catalog.json'), JSON.stringify({
      schema_version: 1, plugins: [{ path: `plugins/${identity}` }],
    }));
    succeeds(runTool(root, 'validate', '--all'));
    callback({ root, plugin, temporary });
  } finally {
    fs.rmSync(temporary, { recursive: true, force: true });
  }
}

function listFiles(directory, prefix = '') {
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const relative = prefix ? `${prefix}/${entry.name}` : entry.name;
    return entry.isDirectory()
      ? listFiles(path.join(directory, entry.name), relative)
      : [relative];
  });
}

test('trusted tooling builds and independently checks all declared host packages', () => {
  withSourceFixture(({ root, plugin, temporary }) => {
    const output = path.join(temporary, 'packages');
    succeeds(runTool(root, 'build', '--plugin', identity, '--host', 'all', '--output', output));
    const index = JSON.parse(fs.readFileSync(path.join(output, 'index.json'), 'utf8'));
    const packages = index.plugins[identity].hosts;
    assert.deepEqual(Object.keys(packages).sort(), ['antigravity', 'claude', 'codex', 'dsh', 'zcode']);

    for (const [host, entry] of Object.entries(packages)) {
      const packageRoot = path.join(output, entry.package_dir);
      const checked = succeeds(runTool(root, 'package', 'check', '--path', packageRoot, '--host', host));
      assert.equal(JSON.parse(checked.stdout).ok, true);
      assert.deepEqual(fs.readdirSync(path.join(packageRoot, referenceDirectory)).sort(), references);
      for (const relative of [skillPath, ...references.map((name) => `${referenceDirectory}/${name}`)]) {
        assert.deepEqual(fs.readFileSync(path.join(packageRoot, relative)), fs.readFileSync(path.join(plugin, relative)));
      }
      const packagedSkill = fs.readFileSync(path.join(packageRoot, skillPath), 'utf8');
      const javaDesign = fs.readFileSync(path.join(packageRoot, referenceDirectory, 'java-design.md'), 'utf8');
      assert.match(packagedSkill, /^description: .*shared logic in any language/m, `${host} skill advertises the cross-language reuse scope`);
      assert.match(packagedSkill, /^description: .*\bRust\b/m, `${host} advertises Rust work beyond shared helpers`);
      assert.match(packagedSkill, /^\| \[Rust\]\(references\/rust\.md\) \|/m, `${host} routes Rust tasks to the packaged reference`);
      const rust = fs.readFileSync(path.join(packageRoot, referenceDirectory, 'rust.md'), 'utf8');
      assert.match(rust, /^## Mandatory prohibitions$[\s\S]+^## Recommendations$[\s\S]+\S/m,
        `${host} keeps mandatory and advisory Rust rules separate`);
      assert.match(packagedSkill, /^## Reuse or extract shared implementations$/m);
      assert.ok(javaDesign.includes('(../SKILL.md#reuse-or-extract-shared-implementations)'));
      assert.ok(fs.existsSync(path.join(packageRoot, iconPath)), 'The CodeStack PNG must be packaged for every host.');
      assert.deepEqual(fs.readFileSync(path.join(packageRoot, iconPath)), fs.readFileSync(path.join(plugin, iconPath)));
      assert.ok(listFiles(packageRoot).every((relative) =>
        !relative.split('/').some((part) => ['tests', 'evals', 'AGENTS.md'].includes(part))),
      'Development instructions, tests and evaluation fixtures must not enter a host package.');
    }

    const antigravityPackage = path.join(output, packages.antigravity.package_dir);
    const antigravityManifest = JSON.parse(fs.readFileSync(path.join(antigravityPackage, 'plugin.json'), 'utf8'));
    assert.equal(antigravityManifest.$schema, 'https://antigravity.google/schemas/v1/plugin.json');
    assert.equal(antigravityManifest.name, identity);
    assert.equal(antigravityManifest.displayName, 'CodeStack');
    assert.equal(antigravityManifest.logo, iconPath);
    assert.ok(antigravityManifest.suggestedPrompts.length <= 3);
    assert.ok(!fs.existsSync(path.join(output, 'antigravity/marketplace.json')));
    const nativeFiles = listFiles(antigravityPackage);
    assert.ok(!nativeFiles.some(relative => relative.startsWith('agents/') ||
      relative.endsWith('openai.yaml') || relative.endsWith('.js') ||
      relative === 'package.json' || relative === 'cordis.patch.yml'));

    const codexPackage = path.join(output, packages.codex.package_dir);
    const codexManifest = JSON.parse(fs.readFileSync(path.join(codexPackage, 'plugin.json'), 'utf8'));
    const codexInterface = codexManifest.extensions['com.openai'].interface;
    assert.equal(codexInterface.logo, `./${iconPath}`);
    assert.equal(codexInterface.composerIcon, `./${iconPath}`);
    const zcodeMarket = JSON.parse(fs.readFileSync(path.join(output, 'zcode/marketplace.json'), 'utf8'));
    const zcodeEntry = zcodeMarket.plugins.find((entry) => entry.name === identity);
    assert.equal(zcodeEntry.displayName, 'CodeStack');
    assert.match(zcodeEntry.icon, /^https:\/\/raw\.githubusercontent\.com\/Zack-Zz\/ai-code\/[0-9a-f]{40}\/plugins\/ai-code-stack-standards\/assets\/codestack\.png$/);
    fs.appendFileSync(path.join(codexPackage, referenceDirectory, 'jpa.md'), '\nUnexpected rule change.\n');
    const tampered = runTool(root, 'package', 'check', '--path', codexPackage, '--host', 'codex');
    assert.notEqual(tampered.status, 0, tampered.stdout + tampered.stderr);
    assert.match(tampered.stdout + tampered.stderr, /jpa\.md/);
  });
});

test('trusted release tools prepare and independently verify CodeStack for all declared hosts', () => {
  withSourceFixture(({ root, temporary }) => {
    const checked = succeeds(runTool(root, 'release', 'check', '--plugin', identity, '--mode', 'draft'));
    const report = JSON.parse(checked.stdout);
    assert.equal(report.ok, true);
    assert.deepEqual(report.pending_acceptance, ['antigravity', 'claude', 'codex', 'dsh', 'zcode']);
    assert.equal(report.publication_ready, false, 'Local checks must not claim frozen-source publication readiness.');
    const output = path.join(temporary, 'release-bundle');
    succeeds(runTool(root, 'release', 'prepare', '--plugin', identity, '--mode', 'draft', '--output', output));
    const verified = succeeds(runTool(root, 'release', 'verify', '--plugin', identity, '--path', output));
    assert.equal(JSON.parse(verified.stdout).ok, true);
    const record = JSON.parse(fs.readFileSync(path.join(output, 'release.json'), 'utf8'));
    for (const host of ['antigravity', 'claude', 'codex', 'dsh', 'zcode']) {
      assert.ok(fs.existsSync(path.join(output, 'installers', `${identity}-${record.version}-${host}-plugin.${host === 'dsh' ? 'tgz' : 'zip'}`)));
      const packageRoot = path.join(output, 'packages', host, identity);
      for (const name of ['README.md', 'README_CN.md']) {
        const readme = fs.readFileSync(path.join(packageRoot, name), 'utf8');
        assert.match(readme, /codestack/);
        assert.ok(readme.includes('(skills/code-standards/references/rust.md)'), `${host} ${name} links the Rust rules`);
        assert.doesNotMatch(readme, /\.\.\//, 'Installed READMEs must not link outside the portable plugin.');
      }
    }
  });
});

const brokenSources = [
  {
    name: 'an unresolved rule reference',
    mutate(plugin) {
      fs.appendFileSync(path.join(plugin, skillPath), '\n[Missing required rule](references/missing-rule.md)\n');
    },
    diagnostic: /missing-rule\.md/,
  },
  ...['jpa.md', 'frontend.md', 'rust.md'].map((rule) => ({
    name: `a required rule omitted from the resource allowlist (${rule})`,
    mutate(plugin) {
      const filename = path.join(plugin, 'product.json');
      const product = JSON.parse(fs.readFileSync(filename, 'utf8'));
      const original = JSON.stringify(product.resources);
      product.resources = product.resources.filter((entry) => entry.source !== `${referenceDirectory}/${rule}`);
      for (const entry of product.resources) {
        if (entry.source === referenceDirectory) {
          entry.include = entry.include.filter((name) => name !== rule);
        }
      }
      assert.notEqual(JSON.stringify(product.resources), original, `The fixture must actually remove the ${rule} allowance.`);
      fs.writeFileSync(filename, JSON.stringify(product));
    },
    diagnostic: new RegExp(rule.replaceAll('.', '\\.')),
  })),
  {
    name: 'a marketplace icon omitted from the resource allowlist',
    mutate(plugin) {
      const filename = path.join(plugin, 'product.json');
      const product = JSON.parse(fs.readFileSync(filename, 'utf8'));
      product.resources = product.resources.filter((entry) => entry.source !== iconPath);
      fs.writeFileSync(filename, JSON.stringify(product));
    },
    diagnostic: /icon_path.*registered PNG/,
  },
  {
    name: 'a Codex interface bound to the wrong skill',
    mutate(plugin) {
      const filename = path.join(plugin, 'adapters/codex/interfaces.json');
      const interfaces = JSON.parse(fs.readFileSync(filename, 'utf8'));
      interfaces.skills['unrelated-skill'] = interfaces.skills['code-standards'];
      delete interfaces.skills['code-standards'];
      fs.writeFileSync(filename, JSON.stringify(interfaces));
    },
    diagnostic: /skills|interface/,
  },
];

for (const mutation of brokenSources) {
  test(`trusted tooling rejects ${mutation.name} before publishing output`, () => {
    withSourceFixture(({ root, plugin, temporary }) => {
      mutation.mutate(plugin);
      const validated = runTool(root, 'validate', '--all');
      assert.equal(validated.status, 2, validated.stdout + validated.stderr);
      assert.match(validated.stdout + validated.stderr, mutation.diagnostic);
      const output = path.join(temporary, 'rejected-output');
      const built = runTool(root, 'build', '--plugin', identity, '--host', 'all', '--output', output);
      assert.equal(built.status, 2, built.stdout + built.stderr);
      assert.equal(fs.existsSync(output), false, 'An invalid plugin must not publish package output.');
    });
  });
}
