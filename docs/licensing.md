# Licensing and terms

This note lists the licences and terms that touch `fusion2solidcraft`, with the source of each claim. It was checked on 2026-12-20
from public pages and from the files of this repository. A claim with no source is marked **unknown**. This note is not legal advice.

## Summary

| Question | Answer | Confidence |
| --- | --- | --- |
| Licence of this repository | MIT, `Copyright (c) 2026 Christof Lauriers` | Certain (`LICENSE`) |
| Third-party code in the repository | None found | High (search of the files, see section 5) |
| May a public tool drive SolidCraft? | SolidCraft is MIT OR Apache-2.0, so yes for the code. Brand rules apply to the name | High |
| May CI install SolidCraft? | The licence allows it. No separate terms for the binaries were found | Medium |
| May the add-in be published? | **Unknown.** The Autodesk agreements were not readable. An Autodesk employee says no | Low |
| Licence of the test designs | Fixtures are self-made (repository licence). Minipolis designs: **unknown** | Section 4 |
| Name "fusion2solidcraft" | **Unknown** for Autodesk. SolidCraft publishes a brand licence | Low |

## 1. The repository

- `LICENSE` is the MIT licence. The copyright line is `Copyright (c) 2026 Christof Lauriers`.
- `pyproject.toml` says `license = {text = "MIT"}`, and `README.md` ends with "MIT."
- The add-in manifest (`addin/FusionBundleExport/FusionBundleExport.manifest`) names the author "fusion2solidcraft" and holds no
  licence field.
- The MIT licence needs its notice in every copy. A wheel, an sdist and the add-in package must each carry `LICENSE`.

## 2. Fusion API and add-in distribution

What the sources say:

- The Autodesk "Fusion publishing guidelines" cover publication in the Autodesk Marketplace. They say the Publisher Agreement governs
  and takes precedence. They recommend the standard App Store installer. They do not say that distribution outside the store is
  forbidden, and they do not say that it is allowed.
  Source: <https://aps.autodesk.com/marketplace/publisher-center/fusion-publisher-guidelines>
- The Autodesk Platform Services terms say that business use, for example commercial software products, falls under different
  terms. That page covers the cloud services. Whether it covers the desktop Python API (`adsk`) is **unknown**.
  The page could not be fetched directly in this check, and the finding comes from a search summary.
  Source: [Autodesk Platform Services Terms](https://www.autodesk.com/company/legal-notices-trademarks/terms-of-service-autodesk360-web-services/forge-platform-web-services-api-terms-of-service)
- The "Autodesk Design and Make Marketplace Terms of Use" and the "Publisher Agreement" were not readable in this check
  (the PDF text did not decode, and the Publisher Agreement was not opened).
  Sources: <https://apps.autodesk.com/Content/pdf/TOU.pdf>, <https://apps.autodesk.com/Content/pdf/Publisher.pdf>
- An Autodesk employee wrote in a forum that Autodesk does not restrict the function or the distribution of add-ins.
  This is an informal post and gives no legal right.
  Source: <https://forums.autodesk.com/t5/fusion-api-and-scripts-forum/legal-amp-license-questions-about-plugin-development/m-p/10089557>
- The Autodesk API samples on GitHub are MIT licensed, according to a forum post by an Autodesk employee.
  Source: <https://forums.autodesk.com/t5/fusion-api-and-scripts-forum/add-ins-license/m-p/8709711>
- Autodesk's own help describes how users run add-ins from GitHub.
  Source: <https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/UsingSamplesFromGitHub_UM.htm>
- The Autodesk general Terms of Use and the trademark page returned HTTP 403 and were not read. What they say on API use and on
  naming a third-party tool is **unknown**.

Reading: publishing the add-in source on a public host looks allowed in practice, and a listing in the Marketplace needs the
Publisher Agreement. No readable Autodesk text confirms either. The add-in uses only Autodesk's `adsk` module, which Fusion
provides at run time, and the repository does not ship it.

## 3. SolidCraft and its CLI

- SolidCraft is licensed under MIT OR Apache-2.0, at the user's option. `LICENSE-MIT` and `LICENSE-APACHE` exist in its
  repository. The copyright line of `LICENSE-MIT` is "2026 SolidCraft contributors".
  Sources: <https://raw.githubusercontent.com/tangency-labs/solidcraft/HEAD/NOTICE>,
  <https://raw.githubusercontent.com/tangency-labs/solidcraft/HEAD/README.md>
- The name, logo, app icon and interface artwork fall under a separate "SolidCraft Brand Licence" (`LICENSE-BRAND`). It allows
  reading, building, running and modifying the material as part of SolidCraft, and showing the name in reviews and tutorials. It
  needs written permission to use the artwork in another product, to distribute the brand material outside SolidCraft, to ship a
  modified build under the SolidCraft name, or to use the name to promote something else.
  Source: <https://raw.githubusercontent.com/tangency-labs/solidcraft/HEAD/LICENSE-BRAND>
- The NOTICE file says SolidCraft is not affiliated with, sponsored by or endorsed by Autodesk. It lists third-party parts:
  the kernel `solidcore` (Apache 2.0), some fonts (SIL OFL 1.1) and release packaging adapted from PhotoCraft (Apache 2.0).
- `DISCLAIMER.md` gives no warranty, no liability and no indemnity. It says a qualified person must check results before a design
  or safety decision. It asks users not to use the maintainers' names to suggest endorsement.
  Source: <https://raw.githubusercontent.com/tangency-labs/solidcraft/HEAD/DISCLAIMER.md>
- `docs/downloads.md` and `docs/mcp.md` hold no licence text, no account rule and no licence key rule. Nothing found says that
  the binaries have a separate EULA. That absence is not proof. The release page was not read.
  Sources: <https://raw.githubusercontent.com/tangency-labs/solidcraft/HEAD/docs/downloads.md>,
  <https://raw.githubusercontent.com/tangency-labs/solidcraft/HEAD/docs/mcp.md>
- The PyPI package `solidcraft` is published by the maintainer "tangencylabs" through GitHub Actions Trusted Publishing, with
  the licence field MIT OR Apache-2.0. The wheel is pure Python (about 707 kB). On first run it downloads `solidcraft-cli` for the
  platform (100 to 250 MB) from the GitHub release, checks it against `SHA256SUMS.txt` and caches it. It uses an installed
  SolidCraft when it finds one. `SOLIDCRAFT_NO_DOWNLOAD=1` turns the download off. The latest version on 2026-12-20 is 0.68.0.
  Source: <https://pypi.org/project/solidcraft/>

Answers:

- **May a public tool drive SolidCraft?** Yes. The licence is permissive, the CLI and the MCP server are documented for outside
  tools, and `fusion2solidcraft` only starts `solidcraft-cli` as a separate process. It links no SolidCraft code.
- **May CI install it?** The licence allows it. Two practical points: the first run downloads 100 to 250 MB from a GitHub release,
  so a CI job needs a cache, and a pinned version with the checksum. A job can also set `SOLIDCRAFT_NO_DOWNLOAD=1` and install
  the CLI from the release page by itself. Whether the release hosts limit automated downloads is **unknown**.
- **May tests depend on it?** Yes. The tests marked `solidcraft` already need `solidcraft-cli`. They stay optional, so a clone
  that has no SolidCraft still runs the other tests.
- **Wording to avoid:** do not name the project as if SolidCraft or Autodesk endorse it. State the independence in the README.

## 4. Test designs and samples

| Item | Origin | Licence |
| --- | --- | --- |
| `tests/fixtures/bundles/*.fusion-bundle` (17) | Built by `tests/fixtures/scripts/make_*.py` | Repository licence (MIT) |
| `tests/converter/data/task8_extrude*` | Taken from the `extrude` fixture bundle | Repository licence (MIT) |
| Minipolis designs (police, gas station, Chassis, Box, scenes) | Fusion project "HexFold" | **Unknown** |
| Public sample and Gallery designs | Not used | Not checked. No Gallery-wide reuse licence was found |

Notes:

- Autodesk's terms say that users keep ownership of the designs that they upload.
- The STEP files carry the generator tags "ST-Developer from STEP Tools" and "Autodesk Translation Framework". These tags name the
  writer program. They are not licence statements.
- No Minipolis bundle or STEP file is in the repository. The acceptance bundles sit in
  `C:\source\personal\fusion2solidcraft-acceptance`. The repository does name the designs in docs and test names, and in the
  research and spike notes.
- The Autodesk Creative Commons page covers Autodesk's own learning content only. It does not name Gallery designs.
  Source: <https://autodesk.com/creativecommons>

Proposed rule for the corpus (the user decides, see the questions):

1. A design goes into the repository only if the author wrote it, or a licence on the design allows redistribution and the
   licence text and its source link go in `tests/fixtures/NOTICE.md`.
2. A design with no stated licence is not used, not even as a bundle.
   This check found no stated licence for Gallery designs.
3. A design the author owns but did not write alone (for example, a shared team project) needs the written agreement of the
   co-owner before its bundle enters the repository.
4. Bundles of designs that fail rule 1 stay outside the repository. A test that needs them is skipped when they are absent.
5. Each bundle has a size limit of 100 KB (already in `docs/test-corpus.md`), which also keeps full designs out.

## 5. Third-party code in the repository

- Run time: `pyproject.toml` has `dependencies = []`. A search of the imports in `converter/` finds the standard library only.
- The add-in imports `adsk`, which Fusion provides. The repository does not contain it.
- Tests: `pytest` is the only outside package (MIT licence, not vendored). This check did not re-read the pytest licence.
  The tests that use `adsk` use fake objects in `tests/addin/` and `tests/fixtures/`.
- `spike/` holds five scripts that import `adsk` and the standard library only.
- A search of all tracked files for "copyright", "licence", "adapted from" and web links found only the repository's own
  `LICENSE` and the notes above. No copied file header exists. The fake Fusion classes were not compared line by line with
  the Autodesk stubs. The author states that they are original work: this is **unverified** here.

## 6. Questions for the user

1. **Copyright line.** Keep `Copyright (c) 2026 Christof Lauriers`, or use another holder name before a public release?
2. **Add-in publication.** Publish the add-in as source in the public repository only, or also in the Autodesk Marketplace?
   The Marketplace needs the Publisher Agreement, which this check could not read. Ask Autodesk (their publisher guidelines list
   `appsubmissions@autodesk.com` in the Japanese version) or accept the repository-only route and its unconfirmed status.
3. **Name.** Keep `fusion2solidcraft`, which has two product names in it? Autodesk's trademark page was not readable. SolidCraft's
   brand licence is silent on tool names that refer to it.
4. **Minipolis designs.** Who owns them, and may their names and descriptions stay in the public docs, test names and research
   notes? Do you want a pass that removes them before release?
5. **Corpus rule.** Approve the five rules of section 4, or change them?
6. **CI and SolidCraft.** Should the second CI job download `solidcraft-cli` on every run (with cache and pinned checksum), or run
   only on a computer that has SolidCraft? A pinned version (0.68.0 today) is the recommendation.
7. **Disclaimer.** Add a short statement to the README that the project is independent of Autodesk and SolidCraft, and that its
   conversion needs a check by a qualified person (as SolidCraft's own disclaimer asks)?
8. **Dependency licences.** Accept `pytest` as a documented development dependency under its MIT licence?
