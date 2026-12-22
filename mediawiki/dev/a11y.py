"""Check the accessibility of Benang Merah's views on the development wiki.

a11y.sh runs this with the wiki served on a free port. It writes a synthetic
Wikithon of its own: thirteen proposals in Indonesian, Javanese and English,
the Wikithon page, which embeds the result, and the result in
a11y.clusters.json, which holds what is hardest to show: a curator's label
with a long unbroken word, a note with a long address, keywords in two
languages, a merged group, a rejected one, borderline marks, unique voices
with their closest groups, members with their similarities and one a curator
moved, proposals new since the last import, suggestions for a group and a
proposal curators turned down for it, decisions an import could not carry
over, an empty proposal and a duplicate with the
engine's English notes, a proposal held back from quotes for a link, which a
reader sees only as a line saying that some proposals are not quoted and a
curator sees with its reason, close proposals in other languages, in the
same group, in another and among the unique voices, and the note that its
proposals look no more alike than chance, with its numbers for curators. Its
writers give an age band of 18 or over, but for one more proposal, outside
the result, which gives none. It turns the reading box on and, where Semantic
MediaWiki can read age bands, asks for a parent's or guardian's agreement for
writers under 18, so that this proposal waits for one. Then it runs
tools/site-check/wiki.mjs on

- Special:BenangMerah, the list of results;
- the result view on Special:BenangMerah, for a reader, and for a curator with
  the controls of the first group open, the notice of a saved action and a
  menu for each decision an import could not carry over;
- the page of one group's proposals, for a reader, and for a curator, with a
  box for each, the close proposals in other languages under them and the
  menu of where to move them, a box for each proposal suggested for the
  group, and one for each proposal turned down for it, with the button that
  takes the decline back;
- the page of the unique voices, the merge page of a group, and
  Special:BenangMerahConsent, for a curator, with the proposals that wait
  for a guardian's agreement put in its form, where the wiki has Semantic
  MediaWiki to list them;
- the result page in the BenangMerah namespace;
- the Wikithon page, which embeds the result;
- a proposal page with the reading box,

in Vector 2022 and MinervaNeue, at 320 and 1280 px wide, each as loaded and
with every fold open. It fails on an axe-core violation of WCAG 2.0, 2.1 or
2.2 at level A or AA, text with less contrast than WCAG AA asks for, a part
wider than the window, or a request outside the wiki, in what the extension
shows: the page title, the subtitle and the page content, or the extension's
own box on a page whose content the wiki writes. The skins' own menus, header
and footer are left to the skins. Last, it fails when the extension raised a
PHP warning or deprecation notice since setup.sh started.

The smoke test does not expect this Wikithon, so run this on a wiki that
setup.sh has just built, and build the wiki again before the smoke test.

Everything it writes is synthetic and says so.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from make_seed import wikithon_page
from smoke import Session, made_now, notices_from_extension, other_settings, run_maintenance

FIXTURE = Path(__file__).with_name("a11y.clusters.json")
PROPOSAL = "WikithonResponse:Accessibility_check_"

# The proposals of the fixture, by number: the form fields of each. 02 also
# has its author's own Indonesian version; 12 has nothing but the form's
# default title, and 13 repeats 01 in other capitals.
PROPOSALS: dict[int, dict[str, str]] = {
    1: {
        "title_id": "Ruang tenang untuk istirahat sebentar",
        "text_id": "Sekolah perlu ruang tenang tempat siswa boleh duduk sebentar saat cemas, tanpa"
        " harus menjelaskan alasannya kepada siapa pun."
        " #RuangTenangUntukSemuaSiswaTanpaHarusMenjelaskanAlasannya",
    },
    2: {
        "title_jv": "Papan sepi kanggo ngaso sedhela",
        "text_jv": "Aku butuh papan sing sepi kanggo lungguh sedhela yen atiku lagi ora kepenak,"
        " tanpa ditakoni kenapa.",
        "title_id": "Tempat sepi untuk beristirahat sebentar",
        "text_id": "Saya butuh tempat yang sepi untuk duduk sebentar kalau hati sedang tidak enak,"
        " tanpa ditanya kenapa.",
    },
    3: {
        "title_id": "Jam terbuka guru BK",
        "text_id": "Guru BK sebaiknya punya jam terbuka setiap hari, jadi siswa bisa datang tanpa"
        " membuat janji dulu.",
    },
    4: {
        "title_en": "A quiet reading corner",
        "text_en": "A quiet reading corner in the library would help students who need a break"
        " from the noise.",
    },
    5: {
        "title_id": "Pojok baca yang tenang",
        "text_id": "Perpustakaan bisa menyediakan pojok baca yang tenang untuk siswa yang butuh"
        " jeda dari keramaian.",
    },
    6: {
        "title_jv": "Tugas kelompok kudu adil",
        "text_jv": "Tugas kelompok kudu dibagi sing adil, aja mung bocah sing pinter wae sing"
        " nggarap kabeh.",
    },
    7: {
        "title_id": "Pembagian tugas kelompok",
        "text_id": "Pembagian tugas kelompok harus adil supaya tidak hanya satu orang yang"
        " mengerjakan semuanya.",
    },
    8: {
        "title_en": "Spread out the tests",
        "text_en": "Exams should be spread out so that we do not have three tests on the same day.",
    },
    9: {
        "title_en": "Not every big test in one week",
        "text_en": "Please do not put several big tests in one week; nobody can study well for"
        " all of them.",
    },
    10: {
        "title_id": "Cerita dari alumni",
        "text_id": "Sekolah bisa mengundang alumni untuk bercerita tentang cara mereka melewati"
        " masa sulit waktu masih sekolah.",
    },
    11: {
        "title_jv": "Olahraga bareng saben Jemuwah",
        "text_jv": "Aku pengin ana olahraga bareng saben Jemuwah esuk, supaya stres sak minggu"
        " bisa ilang sithik.",
    },
    12: {"title_id": "Judul usulan"},
    13: {
        "title_id": "Ruang tenang",
        "text_id": "sekolah perlu ruang tenang tempat siswa boleh duduk sebentar saat cemas,"
        " tanpa harus menjelaskan alasannya kepada siapa pun."
        " #RuangTenangUntukSemuaSiswaTanpaHarusMenjelaskanAlasannya",
    },
}
# The age band each of them gives, so that none waits for a guardian's agreement.
ADULT_BAND = "18-19"
# One more proposal, outside the result, whose writer gives no age band, so that
# it waits for one on Special:BenangMerahConsent.
WAITING = 14
WAITING_FIELDS = {
    "title_id": "Usulan yang menunggu persetujuan wali",
    "text_id": "Usulan sintetis untuk memeriksa daftar usulan yang menunggu persetujuan wali.",
}


def write(session: Session, title: str, text: str, summary: str) -> None:
    answer = session.api(
        action="edit", title=title, text=text, summary=summary, token=session.token()
    )
    if answer.get("edit", {}).get("result") != "Success":
        raise SystemExit(f"FAILED: could not write {title}: {answer}")


def prepare(base: str, mw: Path, work: Path, credentials: dict[str, str]) -> tuple[dict, int]:
    """Write the Wikithon and import its result, made after the proposals; the
    result and its revision id."""
    result = json.loads(FIXTURE.read_text(encoding="utf-8"))
    wikithon = result["wikithon"]["id"]
    writer = Session(base)
    writer.login(credentials["WRITER_USER"], credentials["WRITER_PASS"])
    proposals = {n: fields | {"age_band": ADULT_BAND} for n, fields in PROPOSALS.items()}
    for number, fields in (proposals | {WAITING: WAITING_FIELDS}).items():
        params = {"wikithon": wikithon, **fields, "consent": "yes", "synthetic": "yes"}
        text = "{{WikithonResponse\n" + "".join(f"|{k}={v}\n" for k, v in params.items()) + "}}"
        write(writer, f"{PROPOSAL}{number:02d}", text, "Accessibility check: a synthetic proposal")
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    write(
        admin,
        wikithon,
        wikithon_page(result["wikithon"]["question"]),
        "Accessibility check: a synthetic Wikithon",
    )
    # A result counts only pages older than itself, unless it names their ids.
    result["generated_at"] = made_now()
    made = work / "a11y.clusters.json"
    made.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    run_maintenance(mw, "BenangMerah:importClusters", "--force", str(made))
    made.unlink()
    run_maintenance(mw, "runJobs")
    page = admin.api(action="query", prop="revisions", titles=f"BenangMerah:{wikithon}")
    return result, int(page["query"]["pages"][0]["revisions"][0]["revid"])


def plan(result: dict, revision: int, smw: bool) -> list[dict]:
    """What wiki.mjs checks: each view, who looks at it, what shows that it
    rendered, and, where the wiki writes the content around it, the
    extension's part of the page."""
    wikithon = result["wikithon"]["id"]
    view = f"Special:BenangMerah/{wikithon}"
    consent = {"title": "Special:BenangMerahConsent", "curator": True}
    if smw:
        consent |= {
            "name": "consent page, with the proposals that wait",
            "params": {"bm-wikithon": wikithon, "bm-fill": "all"},
            "ready": ".ext-benangmerah-waiting .ext-benangmerah-member-list",
        }
    else:
        consent |= {"name": "consent page", "ready": "#mw-content-text form"}
    return [
        {
            "name": "list of results",
            "title": "Special:BenangMerah",
            "ready": ".ext-benangmerah-list",
        },
        {"name": "result view", "title": view, "ready": ".ext-benangmerah-group"},
        {
            "name": "result view, curator",
            "title": view,
            "params": {"bm-group": "g1", "bm-saved": str(revision)},
            "curator": True,
            "ready": ".ext-benangmerah-group .ext-benangmerah-notice",
        },
        {
            "name": "proposals of a group",
            "title": view,
            "params": {"bm-members": "g1"},
            "ready": ".ext-benangmerah-member-list",
        },
        {
            "name": "proposals of a group, curator",
            "title": view,
            "params": {"bm-members": "g1"},
            "curator": True,
            "ready": ".ext-benangmerah-form--move",
        },
        {
            "name": "unique voices, curator",
            "title": view,
            "params": {"bm-members": "unique"},
            "curator": True,
            "ready": ".ext-benangmerah-form--move",
        },
        {
            "name": "merge page",
            "title": view,
            "params": {"bm-merge": "g3"},
            "curator": True,
            "ready": ".ext-benangmerah-form--merge",
        },
        consent,
        {
            "name": "result page",
            "title": f"BenangMerah:{wikithon}",
            "ready": ".ext-benangmerah-grouptable",
        },
        {
            "name": "embed",
            "title": wikithon,
            "ready": ".ext-benangmerah-embed",
            "scope": [".ext-benangmerah-embed"],
        },
        {
            "name": "reading box",
            "title": f"{PROPOSAL}01",
            "ready": ".ext-benangmerah-reading",
            "scope": [".ext-benangmerah-reading"],
        },
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--base", required=True, help="Base URL of the wiki")
    parser.add_argument("--mw", required=True, type=Path, help="MediaWiki folder")
    parser.add_argument("--root", required=True, type=Path, help="Repository root")
    parser.add_argument("--work", required=True, type=Path, help="The work folder of the wiki")
    smw = parser.add_mutually_exclusive_group()
    smw.add_argument(
        "--with-smw",
        dest="smw",
        action="store_true",
        default=True,
        help="the wiki has Semantic MediaWiki, the default: check the proposals that wait",
    )
    smw.add_argument(
        "--without-smw",
        dest="smw",
        action="store_false",
        help="it has not, so Special:BenangMerahConsent lists none",
    )
    args = parser.parse_args()
    credentials = dict(
        line.split("=", 1)
        for line in (args.work / "credentials.env").read_text().splitlines()
        if "=" in line
    )
    result, revision = prepare(args.base, args.mw, args.work, credentials)
    targets = args.work / "a11y-targets.json"
    targets.write_text(json.dumps(plan(result, revision, args.smw), indent=1), encoding="utf-8")
    settings: dict = {"BenangMerahReadingBox": True}
    if args.smw:
        # Without Semantic MediaWiki no age band is read, so every proposal would wait.
        settings["BenangMerahGuardianRecord"] = "under18"
    other_settings(args.work, settings)
    try:
        checked = subprocess.run(
            ["node", str(args.root / "tools/site-check/wiki.mjs"), args.base, str(targets)],
            env={
                **os.environ,
                "CURATOR_USER": credentials["CURATOR_USER"],
                "CURATOR_PASS": credentials["CURATOR_PASS"],
            },
            check=False,
        )
    finally:
        other_settings(args.work, None)
        targets.unlink(missing_ok=True)
    ours = notices_from_extension(args.work / "logs" / "error.log")
    if ours:
        print("The extension raised PHP warnings or deprecation notices:", *ours[:3], sep="\n")
    sys.exit(checked.returncode or (1 if ours else 0))


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.stderr.write(error.stdout + error.stderr)
        raise SystemExit(f"FAILED: {' '.join(error.cmd)} exited with {error.returncode}") from None
