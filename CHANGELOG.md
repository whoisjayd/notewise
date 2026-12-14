# Changelog

## [2.0.0](https://github.com/whoisjayd/notewise/compare/v1.8.1...v2.0.0) (2026-12-14)


### ⚠ BREAKING CHANGES

* rewrite v2.0 as an MCP server, skill and CLI
* relicense 2.0 under Apache-2.0
* remove the 1.x application code ahead of the 2.0 rewrite

### Features

* add 2.0 package metadata and the dependency-free domain layer ([c6e630c](https://github.com/whoisjayd/notewise/commit/c6e630c1a1204f01722f794dcd8629bd8ab5d0de))
* add atomic note storage, SQLite repository, settings and logging ([7a04f58](https://github.com/whoisjayd/notewise/commit/7a04f588793e17601186e1dcece8f7a2078b69aa))
* add setup, doctor and update commands ([c702ffc](https://github.com/whoisjayd/notewise/commit/c702ffc5ee7324a937c3e06afa2819e2adaee80f))
* add the MCP server and the notewise command line ([41e0709](https://github.com/whoisjayd/notewise/commit/41e0709f46b16e3a71d70adc36dc24f1ff1fd99b))
* add the video-notes skill, plugin manifests and registry entry ([6cbebcb](https://github.com/whoisjayd/notewise/commit/6cbebcb26560ce564531eb105aa6ae86e2cb24a1))
* add video, note, export and playlist services ([d372581](https://github.com/whoisjayd/notewise/commit/d37258155ffb03ce7f1defd9c949e56841458c58))
* export notes to sanitized HTML, PDF and DOCX ([cf5f726](https://github.com/whoisjayd/notewise/commit/cf5f72658275c9a4e619e74f358af71acab2ddb3))
* fetch metadata and captions with yt-dlp and parse subtitle formats ([35776e7](https://github.com/whoisjayd/notewise/commit/35776e79933057a8d9f38e8135bbe9ffe7fe9e3f))
* finalize notes into a checked book-style chapter ([e6913bb](https://github.com/whoisjayd/notewise/commit/e6913bb45fa24a0edef5a2f4c8b52b912e23e38d))
* mark playlist videos failed and page job items ([97b8555](https://github.com/whoisjayd/notewise/commit/97b8555e9345246369cad4e28c2bf729911c5197))
* rebuild the website and serve the docs from it, replacing Mintlify ([6c9932d](https://github.com/whoisjayd/notewise/commit/6c9932dd9bf59ccf1b9ca735fb9f380b5b11502c))
* require self-contained, verified notes in the skill ([6a5c2d3](https://github.com/whoisjayd/notewise/commit/6a5c2d3d2f5a2b8069598680e9ae638bec03bac1))
* rewrite v2.0 as an MCP server, skill and CLI ([3bfa144](https://github.com/whoisjayd/notewise/commit/3bfa144bbec291184f4b2a71c03e9d538ac64439))
* wire the services to infrastructure in one container ([828cc79](https://github.com/whoisjayd/notewise/commit/828cc790ee8485004ce4946a8c5be13f9c5381a6))


### Bug Fixes

* close the chapter template and require TeX for formulas in the skill ([2e3e99f](https://github.com/whoisjayd/notewise/commit/2e3e99fe28b4cd26f97314896e31d457c5799924))
* **deps:** patch the vulnerable website build tooling ([195fdb7](https://github.com/whoisjayd/notewise/commit/195fdb70d76d8f0c9bb06a581dd0d1b43d355717))
* drop the SQLite warning for a bug NoteWise already avoids ([8476b50](https://github.com/whoisjayd/notewise/commit/8476b50586efa7af9266c4bc3bdec87057794e56))
* drop unassigned characters from file names ([c40e443](https://github.com/whoisjayd/notewise/commit/c40e44341217b6fe39a9f091f720ab90c68d133b))
* give code blocks a visible background in dark HTML and in Word ([2564b09](https://github.com/whoisjayd/notewise/commit/2564b0973111daddbb3c24755c8b684ea976f612))
* harden URL, file and caption handling ([8ca1a8f](https://github.com/whoisjayd/notewise/commit/8ca1a8fb6d6f8ccebdfe5d6d98fb5dec07e0de06))
* keep PATH variables intact when removing the 1.x binary ([f8f58f0](https://github.com/whoisjayd/notewise/commit/f8f58f0f41d202ce0372d6a58fddee32f69a678d))
* make notewise update work on installed copies ([6c88bdb](https://github.com/whoisjayd/notewise/commit/6c88bdb392246cd4a3f9205bb607e5ad998b6751))
* register the running installation, not the first notewise on PATH ([6e4977f](https://github.com/whoisjayd/notewise/commit/6e4977f728edd789561124ea842df3cc176c6ed6))
* remove 1.x only after the new install succeeds ([2456801](https://github.com/whoisjayd/notewise/commit/245680132d940124121226b5632f8f30f8b5ab53))
* **setup:** keep the line endings of a config file ([d74be35](https://github.com/whoisjayd/notewise/commit/d74be35b00dec11f2c62152570c1ec3f585e5072))
* store state with a current SQLite instead of Python's ([49c8433](https://github.com/whoisjayd/notewise/commit/49c8433d7a09579246a716eb68923428fb0ba837))
* **website:** redirect the old documentation links ([a478415](https://github.com/whoisjayd/notewise/commit/a478415a257a33ce7fcd10065a42f029137bfbc3))


### Documentation

* describe 2.0 as released and unwrap prose ([b3982c3](https://github.com/whoisjayd/notewise/commit/b3982c39d1028c2fa48af7de1541881f0aac441b))
* describe failed videos and job paging in the skill ([1b71b50](https://github.com/whoisjayd/notewise/commit/1b71b50c59b56a937d7a46fb95c2faaca755433d))
* load README images from main so a squash merge keeps them ([af90bd2](https://github.com/whoisjayd/notewise/commit/af90bd2135bc037858528951cdbd76f581de0c00))
* redesign the README and social preview around real sample pages ([b076c5c](https://github.com/whoisjayd/notewise/commit/b076c5c3444a6e86c5aaaea0725a4e21633350b4))
* rewrite the project documents for 2.0 ([747d476](https://github.com/whoisjayd/notewise/commit/747d476ce4e4799705053efff5393f27fe36a1eb))


### Miscellaneous Chores

* relicense 2.0 under Apache-2.0 ([9ed4554](https://github.com/whoisjayd/notewise/commit/9ed4554e6b416bfb690aeaa9b5964cc3dc539f88))
* remove the 1.x application code ahead of the 2.0 rewrite ([c8e23fc](https://github.com/whoisjayd/notewise/commit/c8e23fc6c8df487250a0d2d0cced08c6a2ef36fd))
