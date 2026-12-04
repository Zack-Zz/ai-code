const js = require('@eslint/js');
const globals = require('globals');
const { external_sources = {}, transports } = require('./distribution.json');

// These are frozen external installers. The marketplace gate verifies their
// bytes against the source release; local plugins keep their normal lint rules.
const externalInstallers = Object.entries(external_sources).flatMap(([id, source]) =>
    source.hosts.filter(host => transports[host] === 'git-subdir')
        .map(host => `published/${host}/${id}/**`)
);

module.exports = [
    {
        ignores: ['node_modules/**', 'plugins/reed/prototype/dist/**', 'plugins/reed/prototype/.evidence/**', ...externalInstallers]
    },
    js.configs.recommended,
    {
        languageOptions: {
            ecmaVersion: 2022,
            sourceType: 'commonjs',
            globals: {
                ...globals.node,
                ...globals.es2022
            }
        },
        rules: {
            'no-unused-vars': ['error', {
                argsIgnorePattern: '^_',
                varsIgnorePattern: '^_',
                caughtErrorsIgnorePattern: '^_'
            }],
            'no-undef': 'error',
            'eqeqeq': 'warn'
        }
    },
    {
        files: ['plugins/*/adapters/dsh/**/*.js', 'plugins/*/tests/dsh/**/*.mjs', 'published/dsh/**/*.js'],
        languageOptions: { sourceType: 'module' }
    },
    {
        files: ['plugins/reed/prototype/**/*.js', 'plugins/reed/prototype/**/*.mjs'],
        languageOptions: { sourceType: 'module' }
    }
];
