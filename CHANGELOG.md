# Changelog

## [0.9.2](https://github.com/dmealing/plex-axi/compare/v0.9.1...v0.9.2) (2027-01-02)


### Documentation

* ask users what they are building ([#49](https://github.com/dmealing/plex-axi/issues/49)) ([27152b9](https://github.com/dmealing/plex-axi/commit/27152b9f6eaffbb6f7cd2ad6f984466b6a5a41ea))

## [0.9.1](https://github.com/dmealing/plex-axi/compare/v0.9.0...v0.9.1) (2026-12-02)


### Documentation

* add disk I/O guidance to agent instructions ([#44](https://github.com/dmealing/plex-axi/issues/44)) ([0a9c133](https://github.com/dmealing/plex-axi/commit/0a9c1330262e3a5fc7f2009f021e848fda4a7d05))


### Build System

* upgrade MetaObjects to 1.3.0 ([#46](https://github.com/dmealing/plex-axi/issues/46)) ([7da1d08](https://github.com/dmealing/plex-axi/commit/7da1d08de0ab95d933d424e825c3e53801856c43))

## [0.9.0](https://github.com/dmealing/plex-axi/compare/v0.8.1...v0.9.0) (2026-10-24)


### Features

* add playlist delete and key/artist/mood/style filters ([#40](https://github.com/dmealing/plex-axi/issues/40)) ([f24de5a](https://github.com/dmealing/plex-axi/commit/f24de5a5e29746ff43ab4619627d8c2568243fd7))


### Documentation

* lead the PyPI summary with Plex CLI for LLM agents and add ai-agents keyword ([#41](https://github.com/dmealing/plex-axi/issues/41)) ([6277cfd](https://github.com/dmealing/plex-axi/commit/6277cfd708d752b4fb2dcf3316762b60ca155b4c))

## [0.8.1](https://github.com/dmealing/plex-axi/compare/v0.8.0...v0.8.1) (2026-10-05)


### Bug Fixes

* **toolkit:** replace local TOON encoder with shared library and fix newline anchors ([#35](https://github.com/dmealing/plex-axi/issues/35)) ([7bc49a7](https://github.com/dmealing/plex-axi/commit/7bc49a70d09059ff9cced28e6e6473e4ccec5e3d))
* **toon:** quote a key that ends in a newline ([#34](https://github.com/dmealing/plex-axi/issues/34)) ([27feded](https://github.com/dmealing/plex-axi/commit/27feded5cccfd644115d90ed9d592f4862b1acd5))

## [0.8.0](https://github.com/dmealing/plex-axi/compare/v0.7.0...v0.8.0) (2026-10-05)


### Features

* **toolkit:** add importable library of reusable Plex server rules ([#32](https://github.com/dmealing/plex-axi/issues/32)) ([b322b1c](https://github.com/dmealing/plex-axi/commit/b322b1c4890d8d456e373408c3269baacbe3c172))


### Bug Fixes

* correct 27 defects found by live test against a real Plex server ([#31](https://github.com/dmealing/plex-axi/issues/31)) ([8b24d4d](https://github.com/dmealing/plex-axi/commit/8b24d4d0d84c030f1232d4dc7513230c97f0f42a))

## [0.7.0](https://github.com/dmealing/plex-axi/compare/v0.6.1...v0.7.0) (2026-10-03)


### Features

* close the AXI principle gaps found by the 0.6.1 audit ([#28](https://github.com/dmealing/plex-axi/issues/28)) ([e01ce74](https://github.com/dmealing/plex-axi/commit/e01ce7441525d97c300da4d6b25482e1fab21108))

## [0.6.1](https://github.com/dmealing/plex-axi/compare/v0.6.0...v0.6.1) (2026-08-29)


### Build System

* release the isolated developer setup ([#26](https://github.com/dmealing/plex-axi/issues/26)) ([b4f6806](https://github.com/dmealing/plex-axi/commit/b4f68060d92f8bc373a9844ddaaf9302ab1a8ace))

## [0.6.0](https://github.com/dmealing/plex-axi/compare/v0.5.0...v0.6.0) (2026-08-29)


### Features

* install the AXI SessionStart hook, the standard's primary integration ([#23](https://github.com/dmealing/plex-axi/issues/23)) ([6afd7f3](https://github.com/dmealing/plex-axi/commit/6afd7f3f4062706c0c08c7de8e67b5b22a40455e))

## [0.5.0](https://github.com/dmealing/plex-axi/compare/v0.4.0...v0.5.0) (2026-08-29)


### Documentation

* say in the install section that axi-toolkit installs alongside PlexAPI ([#21](https://github.com/dmealing/plex-axi/issues/21)) ([d5cfe82](https://github.com/dmealing/plex-axi/commit/d5cfe8219433a13e7ec03bc250530930288ea0e0))

## [0.4.0](https://github.com/dmealing/plex-axi/compare/v0.3.1...v0.4.0) (2026-08-23)


### Features

* **rows:** give a track row an added column ([33fc6d1](https://github.com/dmealing/plex-axi/commit/33fc6d1d53acc85f7e9686b191e2395c81c7af04))

## [0.3.1](https://github.com/dmealing/plex-axi/compare/v0.3.0...v0.3.1) (2026-08-22)


### Bug Fixes

* **ci:** scan the pull request title and body, and report every location ([#16](https://github.com/dmealing/plex-axi/issues/16)) ([1ef389c](https://github.com/dmealing/plex-axi/commit/1ef389c6603cbbb748273f1b83b4b775e9fdbc5e))

## [0.3.0](https://github.com/dmealing/plex-axi/compare/v0.2.3...v0.3.0) (2026-08-22)


### Features

* **playback:** opt-in playback that does not exist until it is switched on ([#14](https://github.com/dmealing/plex-axi/issues/14)) ([6ae41c2](https://github.com/dmealing/plex-axi/commit/6ae41c252dffe486a12edee8d32d4ae8a3824218))

## [0.2.3](https://github.com/dmealing/plex-axi/compare/v0.2.2...v0.2.3) (2026-08-22)


### Bug Fixes

* **ci:** fail a release that silently dropped a commit, and reject the message that causes it ([#11](https://github.com/dmealing/plex-axi/issues/11)) ([b1f9bb1](https://github.com/dmealing/plex-axi/commit/b1f9bb18ea7d6d9dffc1d44e17c90bd6fc0cd5d3))
* **toon:** satisfy both TOON spec MUST violations and exact-match leak allowances ([b1f9bb1](https://github.com/dmealing/plex-axi/commit/b1f9bb18ea7d6d9dffc1d44e17c90bd6fc0cd5d3))

## [0.2.2](https://github.com/dmealing/plex-axi/compare/v0.2.1...v0.2.2) (2026-08-21)


### Documentation

* make the README legible to a stranger, and fix published metadata ([#8](https://github.com/dmealing/plex-axi/issues/8)) ([ae51fea](https://github.com/dmealing/plex-axi/commit/ae51fea85d6d408b3439efcc9d7ea8debe6f8a55))

## [0.2.1](https://github.com/dmealing/plex-axi/compare/v0.2.0...v0.2.1) (2026-08-21)


### Bug Fixes

* correct filter operators and identifiers for real Plex servers ([#6](https://github.com/dmealing/plex-axi/issues/6)) ([3e8360b](https://github.com/dmealing/plex-axi/commit/3e8360bdd25c1e2c7b02e0eff638ea8637b9b623))

## [0.2.0](https://github.com/dmealing/plex-axi/compare/v0.1.0...v0.2.0) (2026-08-20)


### Features

* add pick, playlist, rate and --user behind an explicit write gate ([#4](https://github.com/dmealing/plex-axi/issues/4)) ([122b598](https://github.com/dmealing/plex-axi/commit/122b5981599cec7c17f888f7fd824b556238f10e))

## 0.1.0 (2026-08-20)


### Features

* add plex-axi, a read-only AXI CLI for per-field music search on Plex ([#1](https://github.com/dmealing/plex-axi/issues/1)) ([5d8ae5b](https://github.com/dmealing/plex-axi/commit/5d8ae5bbabc73ee39cd77bd684380564cbc427d7))


### Bug Fixes

* raise the declared Python floor to 3.10, which PlexAPI already required ([#3](https://github.com/dmealing/plex-axi/issues/3)) ([63f7b7b](https://github.com/dmealing/plex-axi/commit/63f7b7bdec9ba4fdf8541ea9103838d55fde199f))
