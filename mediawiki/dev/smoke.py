# SPDX-License-Identifier: GPL-2.0-or-later
"""End to end checks for the Benang Merah development wiki.

smoke.sh starts the web server and runs this script. It checks, over HTTP:

- the list and result views, in English and Indonesian, for readers, and the
  styles they load; and that only a curator with the consent right sees the
  flagged proposals, each
  with its reasons in the reader's language and the engine's own note, which
  is in English only, after them, labelled as such;
- that each wide table of the extension, the list of results and the table of
  groups on a result page, sits in a box that scrolls on a narrow screen,
  with role="region", a tab stop and a name, and that this check fails when
  the box loses any of them; and that the page loads the script that keeps
  the tab stop only while the box can scroll;
- curator actions with login and CSRF token, through the API and through the
  form on Special:BenangMerah: each makes a new revision with the right edit
  summary, user and tag, a stale base revision is refused as a conflict, an
  undo works, and readers without the right are refused;
- that an issue page with {{#benangmerah:}} follows a curator decision at
  once, before any job runs, since it is made again at each view;
- that a curator can give a label in Balinese script, coded ban-bali as
  MediaWiki codes it, and that a reader of Balinese script then sees it, the
  Latin Balinese label when there is none, and the Indonesian one when there
  is neither, along MediaWiki's fallbacks;
- on the engine's result for the synthetic Wikithon: that it accounts for
  every response, that the wiki keeps the closest proposals in other
  languages that the engine found, as pointers, that a merge through the
  merge page of Special:BenangMerah needs a chosen group and changes nothing
  but the merged group's status, and that Undo merge brings the result back
  exactly. Groups near the threshold differ between CPUs, so
  these checks pick their groups from the result and never expect a count;
- that the result pages point to proposals and keep none of their words,
  however a result arrives: importClusters.php leaves the words out, an edit
  that puts them back is refused, so is importTextFiles.php, and an XML
  import drops them, even from next to a pointer to a neighbour;
- when something goes wrong: that a result page that an XML import filled
  with a result the wiki cannot read, one that does not fit the schema and
  one in a newer format version, is listed, shown and embedded with what is
  wrong, that no curator action works on it, and that importClusters.php
  replaces it only with --force; that a result page cannot be moved, except
  to the title its result names; that of two curators who opened a result at
  the same revision, the second is refused only for a group the first one
  changed, and keeps the note typed; that a note saved after an import, or
  another curator's action, has read the page is never overwritten, at two
  moments on the way to the save where a process of its own is held up, and
  that the same import, run again, carries it over; that the API needs a note
  for op=note,
  and an empty one removes it; that a group id, an operation or a language
  code with wikitext in it, sent to the API or the form, and a proposal id
  with wikitext in it, in a result page a curator saves, show in the error as
  the text they are, never as a link or a template; that curators move
  proposals between groups, into them from the unique voices and out of them,
  one or several at once, and make a new group of some, each move an edit with
  its own summary that undo takes back, refused as a conflict only when a
  group it acts on changed, and never for a withdrawn proposal; that over two
  rounds with curation between them, the second import keeps a confirmed and
  a rejected group, a move and a name, suggests what the engine now puts with
  a kept group, marks a new proposal, lists a note it cannot place and lets go
  of a withdrawn proposal, says so in its edit summary, changes nothing when
  run again, and starts again from the engine with --force; that curators then
  turn the suggestion down through the form, which the next import keeps, see
  it on the list of what they turned down, which readers do not see, take the
  decline back through the form, after which an import would suggest it again,
  and undo that, and undo the decline, move it in through the API, give the
  note on the list to a group through the form and take it off the list
  through the API, each an edit with its own summary that undo takes back,
  refused as a conflict only when what it acts on changed, and never for a
  withdrawn proposal, which no count or list of suggestions or of what was
  turned down takes in; that while
  the wiki is read-only, the form, the API, importClusters.php and the
  consent page say so, with the reason, and save nothing; that with Semantic MediaWiki, an
  export for a misspelt Wikithon id stops and writes nothing; and that a
  result without proposals replaces one with proposals only with --force, and
  its views say that it holds none;
- that once a quoted proposal is opted out, and once its page is deleted,
  Special:BenangMerah shows that it was withdrawn, without its words or its
  name, and counts it nowhere: neither its summary, its group, the result page
  nor the embed, at once; that none of them shows the label and the keywords
  that the engine took from its group, nor offers them in a curator's form;
  that no new revision, raw view, diff or API answer carries the words;
  that it stays so when someone other than its author takes
  the opt-out off; then that the words and the counts come back when a curator
  records its author's consent, and when its page is restored, and that no
  revision of either result page ever held them; that
  the views keep which proposals of a result are used, a maintenance script
  keeps nothing it decides, and a purge of what they keep that the object
  cache refuses is logged and made again by a job;

and on the command line, that exportResponses.php writes one valid record per
synthetic response, leaves out the response that says no and only counts it,
and gives back the same text and dates as data/synthetic/responses.jsonl.

Then consent, on a proposal that the Writer account writes and a result that
quotes it: it is used once its author says yes, and withdrawn at once when the
author takes the yes back, when the Classmate account says yes on the
author's page, or when the author says no; in opt-out mode it is used without
the author's yes; only a curator with the consent right can record consent
given outside the wiki, on Special:BenangMerahConsent, in a log that readers
cannot see, and a
recorded withdrawal wins over the author's yes; a moved proposal is followed,
with or without a redirect; and a consent setting that cannot be used keeps
every proposal out of the views and stops the export, saying why. With
Semantic MediaWiki, the export is checked to agree in each mode.

Then what each revision answered, which Benang Merah records as the revision
is saved: an administrator gives the response template's consent switch a
default, which puts a proposal saved without a yes in the consent category,
yet the proposal stays withdrawn, and so it does once another account adds a
yes, though rendering its author's first revision now would say yes; once the
author saves a yes, it is used. A proposal written with a temporary account,
whose yes is not taken as its author's, is withdrawn too, though opt-out mode
uses it. With Semantic MediaWiki, the export agrees, and leaves out a proposal
kept as a subobject of a page, counted as such. recordConsentAnswers.php skips
a page of Writer's, saved without an answer before the setting named its
namespace, until the page is named with --pages, after a warning; named again,
it records nothing.

Then the guardian's record: with the default rule turned on, a proposal
whose writer gives an age band under 18 waits for a curator's record that a
parent or guardian agreed, while one whose writer is 18 or over is used (on
1.47, without Semantic MediaWiki, no age band can be read, so it waits too);
an age band of 18 or over that Classmate saves on the first page spares it
nothing, nor does one its writer saves later. With no age band property set,
both wait, and a curator's record that the writer is 18 or over lets the
second be used. A page the curator may not read, named on the consent page,
is skipped in the words a title without a page gets, and with Semantic
MediaWiki the page offers no Wikithon whose page the curator may not read; it
tells browsers and caches not to keep it. Once a curator records
the agreement for both pages at once, each in the log with who recorded it,
both are used, and a recorded withdrawal takes the first out again. A value
the setting does not know keeps every proposal out.

Then the rate limit of Special:BenangMerahConsent: with 3 pages an hour in
place of the extension's 1,000, a curator account of the check's own records
consent for one proposal, then for two at once; the next is refused with
MediaWiki's message for a rate limit and recorded nowhere, and saved once the
extension's limit is back.

Then the two rights: as set up by default, the Admin and Curator accounts
hold both the curator right and the consent right. Once a wiki gives them
apart, an account with the curator right only gets the curator controls but
no consent page, no consent log and no flagged proposal or reason, and one
with the consent right only gets those and no curator control; and once a
wiki takes the curator right from administrators, as docs/before-real-data.md
suggests, Admin loses the consent right with it, while Curator keeps both.

Then which pages are proposals: a page in Writer's user space that uses the
response template, in a result next to a proposal, is neither quoted, linked
nor named, and the export leaves it out and only counts it, until the setting
names the User namespace too; a category narrows the proposal pages down; and
a namespace or category setting that cannot be used keeps every proposal out
and stops the export. Then reviewed revisions, on a proposal that Approved
Revs reviews: it is withdrawn until an administrator approves it, still quoted
with the approved words while a change by its author waits for review, and
counted as such by the export, withdrawn at once when a change that waits says
no, and, once a later change is approved, linked as changed since the last
round until a new result names the approved revision, which is then quoted
without rebuilding Semantic MediaWiki's data. Other settings go in a file that
LocalSettings.dev.php reads, removed again whether the checks pass or not.

Then a result that names each proposal's page by its id and the revision the
engine screened: the proposal is quoted; as soon as its author changes it, it
is linked as changed since the last round, without the old words or the new;
quoted again once its words are again the screened ones, and after a move,
since its page keeps its id; withdrawn once its page is deleted, and still
withdrawn when a new page with the same words is created at its title, until
a new result names that page.

Then direction controls, on a proposal whose words, Indonesian version and
title hold them, and a result whose question, label, keyword, note and flag
detail do: every one of the twelve is somewhere, and none shows on the result
view, the curator view, the page of a group's proposals, the result page, the
page that embeds it or the list of results. Each text shows as stored without
them, in an element of its own with dir="auto" or in bdi, and a curator's
label and note are saved without them, as is the edit summary.

Then the borderline mark: on the engine's own result, each group shows the
marks this CPU gave it; on a copy with marks chosen by the test (split, join
and both, the last on a priority group), the result view, the page of a
group's proposals, its merge page, the merge menu, the table of groups on the
result page and the embed mark exactly those groups and say what to check,
in English and Indonesian, and the groups keep their order; a schema 1.0
result, without the field, shows no mark.

Then the note that a result's proposals look no more alike than chance: on the
engine's own result it shows exactly when the engine's check says so; on a
copy whose check says so, the result view, the result page and the embed say
it once, above the groups, in English and Indonesian, curators also get the
numbers in a fold and readers do not, and the groups keep their order; then
each new import of a copy whose check found the proposals more alike than
chance, one whose check did not run and one without the field takes the note
away from every view, the embed included, once the job queue has run, with no
purge.

Then the note that the engine's duplicate check stopped at its limit on work:
on a copy whose summary says so, a curator reads it once, above the flagged
proposals, in English and Indonesian, and a reader does not; a new import of
a copy without the count takes it away.

Then what the engine's screening found, on a result whose flags give each of
its reasons, with a note, and a quote it masked: importClusters.php saves
read_first in their place, without the note or the mask, and says so; no
revision of the result page, in the API or the raw view, names them, and
neither does an XML dump of it; an edit that puts a reason back is refused,
and an XML import drops them too. A reader sees one line saying that some
proposals are not quoted, and no flagged proposal, reason or note, and not
that line either when they may read none of those proposals; a curator
sees each reason and the note, kept apart from the page, and still does after
a curator action; for a result that came in an XML import, a curator sees
read_first and that the reasons are not recorded. Once the wiki keeps the
result from readers who are not curators, the list of results leaves it out
for them, and a page that embeds it links to it instead of showing its
groups.

Then the reading box: off by default; turned on, a proposal's page lists the
close proposal in another language that may be shown, linked, with its title
(its page name without Semantic MediaWiki) and language, in English and
Indonesian, and none that the result flags for personal data, that waits for
a reviewer or that has no page; a reader who may not read the result gets no
box from it; it follows a moved page, tells browsers and caches not to keep
the page, and drops a proposal at once when its author says no; and with the
engine's own neighbours, a synthetic proposal's page lists some of them. On
Special:BenangMerah, a curator sees the same close proposals under each
proposal of the group, with the box off as by default, each with its language
and where it is now, in English and Indonesian, and readers see none; they
follow the move and leave at the no as well.

Then it measures the result views at scale: make_scale.py writes 3,000
synthetic proposal pages and results for 72, 1,000 and 3,000 of them, which
are imported; the reader and curator views of each, the page that merges a
group, the page of a group's proposals, the result page, one curator action,
the Wikithon's page that embeds the result, the list of results, the first
page of a list of 50 results of 1,000 proposals each, and an import above the
page size limit are timed on a web server of their own, and the table is
printed, kept as bench.md in the work folder and added to the summary of a
GitHub Actions run. With those results it checks that the
groups, the unique voices and the flagged proposals of a result (which only
curators with the consent right see), the table of
groups on its result page, the proposals of a long group and the list of
results come a page at a time, each page saying what it shows, the list by the
results its reader may read only, and that a result larger than a page of the
wiki may be is refused, by importClusters.php and by a curator action.

Last, that neither these checks nor setup.sh made the extension raise a PHP
warning or a deprecation notice, since what one release deprecates, a later
one removes.

With --without-smw, for the MediaWiki 1.47 wiki, which has no Semantic
MediaWiki, the export checks are replaced by a check that exportResponses.php
writes nothing and says it needs Semantic MediaWiki. Special:BenangMerah reads
the words it quotes through Semantic MediaWiki too, so there it is checked to
link to each proposal instead of quoting it.

Needs the jsonschema package: uv run --no-project --with jsonschema
--with rfc3339-validator python mediawiki/dev/smoke.py ...
"""

from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import functools
import hashlib
import http.cookiejar
import json
import os
import re
import secrets
import socket
import sqlite3
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from xml.sax.saxutils import escape

from jsonschema import Draft202012Validator, FormatChecker

import make_scale

EXAMPLE = "Wikithon:Contoh_Kesehatan_Mental_di_Sekolah"
SYNTHETIC = "Wikithon:Sintetis_Berani_Bercerita_di_Sekolah"
RESULT_PAGE = f"BenangMerah:{EXAMPLE}"
SYNTHETIC_RESULT_PAGE = f"BenangMerah:{SYNTHETIC}"
ISSUE_PAGE = "Mental_health_at_school"
OPTED_OUT_PAGE = "WikithonResponse:Sintetis_opt_out"
# The Javanese words of an example response, shown as a quote on the result,
# and its author's own Indonesian version, shown after them as a reading aid.
QUOTED_RESPONSE = "WikithonResponse:Contoh_ruang_curhat"
QUOTED_WORDS = "Aku pengin ruang BK sing kepenak"
QUOTED_GLOSS = "Saya ingin ruang BK yang nyaman"
GROUP_LABEL = "ruang BK yang nyaman"
# What readers see instead of a withdrawn proposal's words; and, without
# Semantic MediaWiki, instead of the words of one that is not. Lists and
# counts leave a withdrawn proposal out.
WITHDRAWN = "This proposal was withdrawn, so its words are not shown."
# What readers see instead of the words of a proposal whose page changed since
# the result was made, which the engine has not screened.
CHANGED = "Not quoted here: this proposal changed since the last round"
ELSEWHERE = "Read the author's own words on the proposal's page."
# The example result again, for another Wikithon, with the page and revision
# of each proposal, as the engine makes a result from an export of this wiki:
# the views keep which of its proposals are used (see DecisionCache), and a
# page that embeds it.
CACHED_WIKITHON = "Wikithon:Smoke_test_cached"
CACHED_RESULT_PAGE = f"BenangMerah:{CACHED_WIKITHON}"
CACHED_EMBED_PAGE = "Smoke_test_cached_result"
EXAMPLE_PROPOSALS = (
    "WikithonResponse:Contoh_judul_templat",
    "WikithonResponse:Contoh_konselor_teman",
    "WikithonResponse:Contoh_ruang_curhat",
)
# The job that purges again what the views keep, when the object cache refused
# a purge (see DecisionPurgeJob), and the log of the extension's warnings, in
# the work folder (see LocalSettings.dev.php).
PURGE_JOB = "benangMerahPurgeDecisions"
EXTENSION_LOG = Path("logs") / "benangmerah.log"
# A result brought in by an XML import, and taken out again afterwards.
IMPORTED_WIKITHON = "Wikithon:Smoke_test_import"
IMPORTED_PAGE = f"BenangMerah:{IMPORTED_WIKITHON}"
# A Wikithon that the consent checks make a result for, a proposal that Writer
# writes for it, and the titles it is moved to. No title is part of another,
# so names() tells them apart.
CONSENT_WIKITHON = "Wikithon:Smoke_test_consent"
CONSENT_RESULT_PAGE = f"BenangMerah:{CONSENT_WIKITHON}"
WRITER_PAGE = "WikithonResponse:Smoke_test_proposal_by_Writer"
MOVED_PAGE = "WikithonResponse:Smoke_test_proposal_moved"
RENAMED_PAGE = "WikithonResponse:Smoke_test_proposal_renamed"
# Its synthetic words in Javanese, and its author's own Indonesian version.
WRITER_WORDS = "Iki usulan sintetis kanggo nguji persetujuan"
WRITER_GLOSS = "Ini usulan sintetis untuk menguji persetujuan"
# A Wikithon whose result quotes a proposal that Writer saves without a yes
# and names one that a temporary account writes; and a page that holds a
# proposal of its own and another one as a subobject. The response template,
# and the start of its consent switch, which the check gives a default, as an
# administrator might while tidying the template.
ANSWERS_WIKITHON = "Wikithon:Smoke_test_answers"
ANSWERS_RESULT_PAGE = f"BenangMerah:{ANSWERS_WIKITHON}"
ANSWERED_PAGE = "WikithonResponse:Smoke_test_saved_answer"
TEMPORARY_PAGE = "WikithonResponse:Smoke_test_temporary_account"
SUBOBJECT_PAGE = "WikithonResponse:Smoke_test_subobjects"
ANSWERED_WORDS = "Usulan sintetis yang jawabannya dicatat saat disimpan"
KONSELOR = "WikithonResponse:Contoh_konselor_teman"
TEMPLATE = "Template:WikithonResponse"
CONSENT_SWITCH = "{{#switch:{{lc:{{{consent|}}}}}|"
CONSENT_DEFAULT = "{{#switch:{{lc:{{{consent|}}}}}{{#if:{{{consent|}}}||yes}}|"
# A Wikithon whose result quotes a proposal of a writer under 18 and names
# one of a writer of 18 or over, both synthetic. The note under a result while
# a guardian's agreement is needed for writers under 18.
GUARDIAN_WIKITHON = "Wikithon:Smoke_test_guardian"
GUARDIAN_RESULT_PAGE = f"BenangMerah:{GUARDIAN_WIKITHON}"
YOUNG_PAGE = "WikithonResponse:Smoke_test_young_writer"
ADULT_PAGE = "WikithonResponse:Smoke_test_adult_writer"
YOUNG_WORDS = "Usulan sintetis dari penulis yang belum 18 tahun"
NO_SUCH_PAGE = "WikithonResponse:Smoke_test_page_that_was_never_written"
NOT_READABLE = "this title does not name a page you may read: {}."
GUARDIAN_NOTE = "is shown only once a curator also recorded that a parent or guardian agreed"
NO_GUARDIAN = "no parent's or guardian's agreement recorded"
GUARDIAN_WITHDRAWN = "parent's or guardian's agreement withdrawn"
RECORD_WITHDRAWN = "The agreement, or the record of 18 or over, was withdrawn."
WAITING_SECTION = 'class="ext-benangmerah ext-benangmerah-waiting"'
NOT_ASKED = "This wiki does not ask for a parent's or guardian's agreement"
NEEDS_SMW = "the list needs Semantic MediaWiki, as the export does"
NONE_WAITING = "No proposal for {} waits for a parent's or guardian's agreement."
# A low rate limit for Special:BenangMerahConsent, as pages and seconds, in
# place of the 1,000 an hour of extension.json, and four proposals to record:
# one more than it allows.
CONSENT_LIMIT = [3, 3600]
LIMIT_WIKITHON = "Wikithon:Smoke_test_limit"
LIMIT_PAGES = tuple(f"WikithonResponse:Smoke_test_limit_{n}" for n in range(1, 5))
# The file in the work folder where LocalSettings.dev.php finds other settings
# for which proposals are used, and what the views say about consent.
CONSENT_SETTINGS = "consent-settings.json"
CONSENT_NOTE = "only with consent"
OPT_OUT_NOTE = "are left out of every export"
SETTINGS_ERROR = "ext-benangmerah-settings-error"
# A Wikithon that the checks of proposal pages make a result for: a proposal
# in the WikithonResponse namespace, and a page in Writer's user space that
# uses the same template, with words of its own. The result quotes the user
# page and names both.
PAGES_WIKITHON = "Wikithon:Smoke_test_pages"
PAGES_RESULT_PAGE = f"BenangMerah:{PAGES_WIKITHON}"
SCOPE_PAGE = "WikithonResponse:Smoke_test_scope_proposal"
SCOPE_WORDS = "Usulan sintetis di halaman usulan"
USER_WORDS = "Usulan sintetis di halaman pengguna"
# A Wikithon that the checks of reviews make a result for, and a proposal on
# a page that Approved Revs reviews, as LocalSettings.dev.php has it review
# only pages whose titles start like this one. The words of each version.
REVIEW_WIKITHON = "Wikithon:Smoke_test_review"
REVIEW_RESULT_PAGE = f"BenangMerah:{REVIEW_WIKITHON}"
REVIEWED_PAGE = "WikithonResponse:Smoke_test_reviewed_proposal"
FIRST_WORDS = "Versi pertama usulan sintetis yang ditinjau"
SECOND_WORDS = "Versi kedua usulan sintetis yang ditinjau"
# A Wikithon whose result names its proposal's page and revision, the page, the
# title it is moved to, and the words before and after an edit.
PIN_WIKITHON = "Wikithon:Smoke_test_pinned"
PIN_RESULT_PAGE = f"BenangMerah:{PIN_WIKITHON}"
PINNED_PAGE = "WikithonResponse:Smoke_test_pinned_proposal"
PINNED_MOVED = "WikithonResponse:Smoke_test_moved_pin"
PINNED_WORDS = "Usulan sintetis yang kata-katanya sudah diperiksa"
PINNED_EDITED = "Usulan sintetis yang diubah sesudah putaran"
# A Wikithon whose result, and a proposal whose page and title, hold the
# direction controls, which no view shows; and a page that embeds the result.
# A title can hold only the isolates and U+061C: MediaWiki leaves the others out.
DIRECTION_CONTROLS = "\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
DIRECTION_WIKITHON = "Wikithon:Smoke_test_direction"
DIRECTION_RESULT_PAGE = f"BenangMerah:{DIRECTION_WIKITHON}"
DIRECTION_PAGE = "WikithonResponse:Smoke_test_direction_\u2067kanan\u2069_\u061ckiri"
DIRECTION_ISSUE_PAGE = "Smoke_test_direction_issue"
# The proposal's synthetic words in Javanese, and its author's own Indonesian version.
DIRECTION_WORDS = "Usulan sintetis kanggo nguji arah tulisan, kelas 12"
DIRECTION_GLOSS = "Usulan sintetis untuk menguji arah tulisan, kelas 12"
# A copy of the engine's synthetic result with borderline marks chosen by the
# test, a page that embeds it, and the example result as schema 1.0, which
# has no marks. What the views say for each kind of mark.
BORDERLINE_WIKITHON = "Wikithon:Smoke_test_borderline"
BORDERLINE_RESULT_PAGE = f"BenangMerah:{BORDERLINE_WIKITHON}"
BORDERLINE_ISSUE_PAGE = "Smoke_test_borderline_issue"
SCHEMA_10_WIKITHON = "Wikithon:Smoke_test_schema_1_0"
SCHEMA_10_RESULT_PAGE = f"BenangMerah:{SCHEMA_10_WIKITHON}"
BORDERLINE_CHIP = "ext-benangmerah-chip--borderline"
# A copy of the engine's synthetic result with a chance check chosen by the
# test, a page that embeds it, and what the note and its numbers say.
CHANCE_WIKITHON = "Wikithon:Smoke_test_chance"
CHANCE_RESULT_PAGE = f"BenangMerah:{CHANCE_WIKITHON}"
CHANCE_ISSUE_PAGE = "Smoke_test_chance_issue"
CHANCE_CHECK = {
    "available": True,
    "pairs": 2209,
    "at_or_above_floor": 33,
    "by_chance": 31.0312,
    "p": 0.3854,
    "alpha": 0.05,
    "unrelated": True,
}
CHANCE_NOTE = {
    "en": "These proposals are not more alike than unrelated texts would be by chance; read the"
    " suggested groups as weak hints.",
    "id": "Usulan-usulan ini tidak lebih mirip daripada teks yang tidak berkaitan, yang hanya"
    " mirip secara kebetulan; anggap kelompok yang disarankan sebagai petunjuk lemah.",
}
CHANCE_NUMBERS = (
    "33 of the 2,209 pairs of proposals that the engine compared are at least as similar as its"
    " floor.",
    "Different sentences would give about 31 such pairs by chance.",
    "Chance alone gives as many or more 39% of the time; the engine counts proposals as more"
    " alike than chance only below 5%.",
)
# A copy of the engine's synthetic result whose duplicate check stopped at its
# limit on work, and what curators read about it.
UNCHECKED_WIKITHON = "Wikithon:Smoke_test_unchecked"
UNCHECKED_RESULT_PAGE = f"BenangMerah:{UNCHECKED_WIKITHON}"
UNCHECKED_NOTE = {
    "en": "The engine reached its limit on work before it had compared every proposal with all"
    " the earlier ones, so some proposals that are nearly the same as an earlier one may not be"
    " flagged here.",
    "id": "Mesin mencapai batas kerjanya sebelum selesai membandingkan setiap usulan dengan"
    " semua usulan sebelumnya, jadi sebagian usulan yang hampir sama dengan usulan sebelumnya"
    " mungkin tidak ditandai di sini.",
}
# The reading box: a proposal whose page shows it, a close one in Javanese, one
# the result flags for personal data, one that waits for a reviewer (Approved
# Revs reviews only titles that start with Smoke_test_reviewed), and one without
# a page, in a result that names them as each other's neighbours.
READING_WIKITHON = "Wikithon:Smoke_test_reading"
READING_RESULT_PAGE = f"BenangMerah:{READING_WIKITHON}"
READING_PAGE = "WikithonResponse:Smoke_test_reading_box"
READING_MOVED_PAGE = "WikithonResponse:Smoke_test_reading_box_moved"
READING_CLOSE = "WikithonResponse:Smoke_test_reading_close"
READING_SCREENED = "WikithonResponse:Smoke_test_reading_screened"
READING_UNREVIEWED = "WikithonResponse:Smoke_test_reviewed_reading"
READING_MISSING = "WikithonResponse:Smoke_test_reading_missing"
READING_CLOSE_TITLE = "Usulan sintetis kanggo nguji kothak wacan"
# A result with what the engine's screening found, which only curators with the
# consent right see.
REASONS_WIKITHON = "Wikithon:Smoke_test_reasons"
REASONS_RESULT_PAGE = f"BenangMerah:{REASONS_WIKITHON}"
REASONS_IMPORTED_WIKITHON = "Wikithon:Smoke_test_reasons_import"
REASONS_IMPORTED_PAGE = f"BenangMerah:{REASONS_IMPORTED_WIKITHON}"
REASONS_ISSUE_PAGE = "Smoke_test_reasons_issue"
REASONS_NOTE = "Smoke test: the engine's own note on what its screening found."
SCREENING = ("personal_data", "link", "needs_care", "unscreened_script", "too_long")
NOT_QUOTED = "Some proposals are not quoted here. Each of them can be read on its own page."
BORDERLINE_SAYS = {
    "split": "this group would split",
    "join": "more proposals would join",
    "hint": "The mark is a hint about the grouping",
    "embed": "may draw this group differently",
    "legend": "sit at the edge of the engine's threshold",
    "option": ", borderline</option>",
    "id": "Di ambang batas",
}
# The tables with too many columns for a narrow screen, which scroll in a box.
WIDE_TABLES = ("ext-benangmerah-list", "ext-benangmerah-grouptable")
SCROLL_BOX = re.compile(r"<div\b[^>]*\bclass=[\"']?ext-benangmerah-scroll\b[^>]*>")
# Elements without an end tag.
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}
# Each entry in the PHP notice log starts with the time it was logged.
LOG_ENTRY = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d ")

# When things go wrong. Result pages that an XML import fills with something
# the wiki cannot read: one that does not fit the schema, one in a format
# version the wiki does not read, and one under the title of another Wikithon,
# which a move puts right.
BROKEN_WIKITHON = "Wikithon:Smoke_test_broken"
BROKEN_RESULT_PAGE = f"BenangMerah:{BROKEN_WIKITHON}"
NEWER_WIKITHON = "Wikithon:Smoke_test_newer_format"
NEWER_RESULT_PAGE = f"BenangMerah:{NEWER_WIKITHON}"
MISPLACED_WIKITHON = "Wikithon:Smoke_test_misplaced"
MISPLACED_RESULT_PAGE = f"BenangMerah:{MISPLACED_WIKITHON}_elsewhere"
# Two curators at work on one result, from the same revision.
CURATORS_WIKITHON = "Wikithon:Smoke_test_two_curators"
CURATORS_RESULT_PAGE = f"BenangMerah:{CURATORS_WIKITHON}"
# A result that a curator works on while a script is on its way to saving it, and
# the file that LocalSettings.dev.php writes while it holds that script up.
MEANWHILE_WIKITHON = "Wikithon:Smoke_test_meanwhile"
MEANWHILE_RESULT_PAGE = f"BenangMerah:{MEANWHILE_WIKITHON}"
HELD_FILE = "held.txt"
# A copy of the engine's result that curators regroup.
REGROUP_WIKITHON = "Wikithon:Smoke_test_regroup"
REGROUP_RESULT_PAGE = f"BenangMerah:{REGROUP_WIKITHON}"
REGROUP_MISSING = "WikithonResponse:Smoke_test_regroup_withdrawn"
CARRY_WIKITHON = "Wikithon:Smoke_test_carry"
CARRY_RESULT_PAGE = f"BenangMerah:{CARRY_WIKITHON}"
CARRY_NOTE = "Synthetic note from the smoke test"
CARRY_LABEL = "Synthetic name from the smoke test"
# A reason in the file that LocalSettings.dev.php names as $wgReadOnlyFile
# puts the wiki in read-only mode.
READ_ONLY_FILE = "read-only.txt"
READ_ONLY_REASON = "Smoke test: the wiki is read-only for a moment"
READ_ONLY_WIKITHON = "Wikithon:Smoke_test_read_only"
# A result without proposals, and a misspelt Wikithon id that no page names.
EMPTY_WIKITHON = "Wikithon:Smoke_test_empty_result"
EMPTY_RESULT_PAGE = f"BenangMerah:{EMPTY_WIKITHON}"
MISSPELT = EXAMPLE[:-1]
# A group id, an operation or a language code as someone might send it, with a
# link, a template and bold type in it, none of which an error should render.
WIKITEXT_ID = "[[Special:Version|a link]] {{SITENAME}} '''bold'''"

checks = 0


def check(condition: bool, what: str, detail: str = "") -> None:
    """Count a passed check, or stop with what failed and, if given, why."""
    global checks
    if not condition:
        raise SystemExit(f"FAILED: {what}" + (f" ({detail})" if detail else ""))
    checks += 1
    print(f"ok {checks}: {what}")


class Session:
    """A browser-like client with its own cookies."""

    def __init__(self, base: str, timeout: float = 60) -> None:
        self.base = base
        self.timeout = timeout
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def get(self, path: str, **params: str) -> tuple[int, str, str]:
        url = f"{self.base}/{path}"
        if params:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
        return self._open(urllib.request.Request(url))

    def post(self, path: str, data: dict[str, str]) -> tuple[int, str, str]:
        body = urllib.parse.urlencode(data).encode("utf-8")
        return self._open(urllib.request.Request(f"{self.base}/{path}", data=body))

    def _open(self, request: urllib.request.Request) -> tuple[int, str, str]:
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                return response.status, response.geturl(), response.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            return error.code, error.geturl(), error.read().decode("utf-8")

    def api(self, **params: str) -> dict:
        params = {"format": "json", "formatversion": "2", "errorformat": "plaintext", **params}
        if params.get("action") == "query":
            status, _, body = self.get("api.php", **params)
        else:
            status, _, body = self.post("api.php", params)
        if status != 200:
            raise SystemExit(f"FAILED: API answered {status}")
        return json.loads(body)

    def token(self, kind: str = "csrf") -> str:
        return self.api(action="query", meta="tokens", type=kind)["query"]["tokens"][f"{kind}token"]

    def login(self, user: str, password: str) -> None:
        answer = self.api(
            action="clientlogin",
            username=user,
            password=password,
            logintoken=self.token("login"),
            loginreturnurl=f"{self.base}/",
        )
        check(
            answer.get("clientlogin", {}).get("status") == "PASS",
            f"{user} logs in with clientlogin",
        )


class Forms(HTMLParser):
    """Collect the forms of a page with their fields, menus and buttons."""

    def __init__(self) -> None:
        super().__init__()
        self.forms: list[dict] = []
        self.menu: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value or "" for name, value in attrs}
        if tag == "form":
            self.forms.append({"attrs": values, "fields": {}, "buttons": [], "menus": {}})
        elif not self.forms:
            return
        elif tag == "input" and "name" in values:
            self.forms[-1]["fields"][values["name"]] = values.get("value", "")
        elif tag == "button" and values.get("name"):
            self.forms[-1]["buttons"].append((values["name"], values.get("value", "")))
        elif tag == "select" and values.get("name"):
            self.menu = values["name"]
            self.forms[-1]["menus"][self.menu] = []
        elif tag == "option" and self.menu:
            self.forms[-1]["menus"][self.menu].append(values.get("value", ""))

    def handle_endtag(self, tag: str) -> None:
        if tag == "select":
            self.menu = None


def forms_of(html: str) -> list[dict]:
    parser = Forms()
    parser.feed(html)
    return parser.forms


class ScrollBoxes(HTMLParser):
    """Find the extension's wide tables, the scroll box around each, and the text of every id."""

    def __init__(self) -> None:
        super().__init__()
        self.open: list[tuple[str, dict[str, str]]] = []
        self.tables: list[tuple[str, dict[str, str] | None]] = []
        self.text: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value or "" for name, value in attrs}
        classes = values.get("class", "").split()
        if tag == "table":
            for name in set(WIDE_TABLES) & set(classes):
                boxes = [
                    box
                    for element, box in self.open
                    if element == "div" and "ext-benangmerah-scroll" in box.get("class", "").split()
                ]
                self.tables.append((name, boxes[-1] if boxes else None))
        if "id" in values:
            self.text.setdefault(values["id"], "")
        if tag not in VOID:
            self.open.append((tag, values))

    def handle_endtag(self, tag: str) -> None:
        for depth in range(len(self.open) - 1, -1, -1):
            if self.open[depth][0] == tag:
                del self.open[depth:]
                return

    def handle_data(self, data: str) -> None:
        for _, values in self.open:
            if "id" in values:
                self.text[values["id"]] += data


def scroll_box_problems(html: str) -> list[str]:
    """What keeps a wide table on the page from scrolling in a named box that takes focus."""
    parser = ScrollBoxes()
    parser.feed(html)
    parser.close()
    if not parser.tables:
        return ["no wide table of the extension on the page"]
    problems = []
    for name, box in parser.tables:
        if box is None:
            problems.append(f"{name} is not in a scroll box")
            continue
        if box.get("role") != "region":
            problems.append(f"the box of {name} has no role region")
        if box.get("tabindex") != "0":
            problems.append(f"the box of {name} is not a tab stop")
        label = box.get("aria-label", "").strip()
        target = box.get("aria-labelledby", "")
        if not label and not (target and parser.text.get(target, "").strip()):
            problems.append(f"the box of {name} has no name")
    return problems


def box_without(html: str, attribute: str) -> str:
    """The page with one attribute taken out of the first scroll box."""
    return SCROLL_BOX.sub(
        lambda box: re.sub(
            rf"\s{attribute}(?=[\s=/>])(=(\"[^\"]*\"|'[^']*'|[^\s>]*))?", "", box.group(0)
        ),
        html,
        count=1,
    )


def latest_revision(session: Session, title: str) -> dict:
    page = session.api(
        action="query",
        prop="revisions",
        titles=title,
        rvprop="ids|user|comment|tags|content",
        rvslots="main",
    )["query"]["pages"][0]
    revision = page["revisions"][0]
    revision["data"] = json.loads(revision["slots"]["main"]["content"])
    return revision


def group(revision: dict, group_id: str) -> dict:
    return next(g for g in revision["data"]["groups"] if g["id"] == group_id)


def places(revision: dict) -> dict[str, str]:
    """Where a result places each proposal: a group id, or unique."""
    out = {voice["response_id"]: "unique" for voice in revision["data"]["unique"]}
    for entry in revision["data"]["groups"]:
        out.update(dict.fromkeys(entry["members"], entry["id"]))
    return out


def status_of(entry: dict) -> str:
    return entry.get("curation", {}).get("status", "auto")


def form_for(html: str, op: str, group_id: str) -> dict | None:
    """The curator form for one operation on one group, if the page has it."""
    return next(
        (
            f
            for f in forms_of(html)
            if f"ext-benangmerah-form--{op}" in f["attrs"].get("class", "").split()
            and f["fields"].get("bm-group") == group_id
        ),
        None,
    )


def submit(session: Session, base: str, form: dict, **values: str) -> tuple[int, str, str]:
    """Post a form as a browser would, with some of its values chosen."""
    action = urllib.parse.urljoin(base + "/", form["attrs"]["action"])
    return session.post(action[len(base) + 1 :], {**form["fields"], **values})


def link(html: str, text: str) -> str | None:
    """Where the link with this text leads, if the page has one."""
    found = re.search(rf'<a href="([^"]*)"[^>]*>{re.escape(text)}</a>', html)
    return unescape(found.group(1)) if found else None


def follow(session: Session, base: str, href: str | None) -> tuple[int, str, str]:
    """Open a link of a page as a browser would, or answer 0 without one."""
    if href is None:
        return 0, "", ""
    url = urllib.parse.urljoin(base + "/", href)
    return session.get(url[len(base) + 1 :])


def section(html: str, group_id: str) -> str:
    """The HTML of one group's section on a result view, or "" without one."""
    start = html.find(f'id="ext-benangmerah-{group_id}"')
    return "" if start < 0 else html[start : html.find("</section>", start)]


def stats(html: str) -> dict[str, str]:
    """The counts of a result's summary, by label, as a view shows them."""
    return dict(
        re.findall(
            r'<div class="ext-benangmerah-stat"><dt>([^<]*)</dt><dd>([^<]*)</dd></div>', html
        )
    )


def total(html: str) -> str | None:
    """How many proposals a result's summary counts, under the label for one or for more."""
    counts = stats(html)
    return counts.get("Proposals", counts.get("Proposal"))


def cache_control(session: Session, title: str) -> str:
    """The Cache-Control header a view of a page answers with."""
    url = f"{session.base}/index.php?" + urllib.parse.urlencode({"title": title, "uselang": "en"})
    with session.opener.open(urllib.request.Request(url), timeout=session.timeout) as response:
        return response.headers.get("Cache-Control", "")


def embed_facts(html: str) -> list[str]:
    """What the embed on a page says of each priority group: its size and languages."""
    return re.findall(r'<span class="ext-benangmerah-embed-facts">([^<]*)</span>', html)


def result_dump(pages: list[tuple[str, dict]], comment: str) -> str:
    """An XML dump of result pages, each a title and its result, as importDump.php reads it."""
    timestamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return (
        '<mediawiki xmlns="http://www.mediawiki.org/xml/export-0.11/"'
        ' version="0.11" xml:lang="en">\n'
        + "".join(
            "  <page>\n"
            f"    <title>{escape(title)}</title>\n"
            "    <revision>\n"
            f"      <timestamp>{timestamp}</timestamp>\n"
            "      <contributor><username>Smoke test</username></contributor>\n"
            f"      <comment>{escape(comment)}</comment>\n"
            "      <model>BenangMerahClusters</model>\n"
            "      <format>application/json</format>\n"
            '      <text xml:space="preserve">'
            f"{escape(json.dumps(data, ensure_ascii=False))}</text>\n"
            "    </revision>\n"
            "  </page>\n"
            for title, data in pages
        )
        + "</mediawiki>\n"
    )


def run_maintenance(mw: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["php", "maintenance/run.php", *args], cwd=mw, capture_output=True, text=True, check=True
    )


def words_in(document: dict) -> list[str]:
    """Where a result carries proposals' words: each excerpt, or pointer to a
    neighbour, with text or a reading aid, and the dictionary glosses."""
    excerpts = (
        [
            (f"/groups/{g}/representatives/{r}", excerpt)
            for g, entry in enumerate(document.get("groups", []))
            for r, excerpt in enumerate(entry.get("representatives", []))
        ]
        + [(f"/unique/{u}", excerpt) for u, excerpt in enumerate(document.get("unique", []))]
        + [
            (f"/neighbours/{rid}/{n}", pointer)
            for rid, pointers in document.get("neighbours", {}).items()
            for n, pointer in enumerate(pointers)
        ]
    )
    found = [path for path, excerpt in excerpts if "text" in excerpt or "gloss" in excerpt]
    return found + (["/glosses"] if "glosses" in document else [])


def quotes(text: str) -> bool:
    """Whether some text holds the quoted proposal's words or its author's own version."""
    return QUOTED_WORDS in text or QUOTED_GLOSS in text


def names(html: str, title: str) -> bool:
    """Whether a page names or links a wiki page, with underscores or spaces in its title."""
    key = title.split(":", 1)[1]
    return key in html or key.replace("_", " ") in html


def every_revision(session: Session, title: str) -> list[dict]:
    """Every revision of a page, oldest first, with its content."""
    params = {
        "action": "query",
        "prop": "revisions",
        "titles": title,
        "rvprop": "ids|content",
        "rvslots": "main",
        "rvlimit": "50",
        "rvdir": "newer",
    }
    revisions: list[dict] = []
    while True:
        answer = session.api(**params)
        revisions += answer["query"]["pages"][0].get("revisions", [])
        if "continue" not in answer:
            return revisions
        params.update(answer["continue"])


def check_reader_views(anon: Session, curator: Session, smw: bool) -> None:
    status, _, html = anon.get("index.php", title="Special:BenangMerah", uselang="en")
    check(status == 200 and "ext-benangmerah-list" in html, "the list of results loads")
    check(f"Special:BenangMerah/{EXAMPLE}" in html, "the list links to the example result")
    check("Synthetic" in html, "the list marks the example result as synthetic")
    check(
        f"Special:BenangMerah/{SYNTHETIC}" in html,
        "the list links to the engine's result for the synthetic Wikithon",
    )

    status, _, html = anon.get("index.php", title=f"Special:BenangMerah/{EXAMPLE}", uselang="en")
    check(status == 200 and 'id="ext-benangmerah-g1"' in html, "the result view shows group g1")
    if smw:
        quote = html.find(QUOTED_WORDS)
        label = html.find("The author's own version in Indonesian")
        check(
            0 < quote < label < html.find(QUOTED_GLOSS),
            "the original Javanese words, read from the proposal's page, come before the labelled "
            "Indonesian version",
        )
        check('lang="jv"' in html, "the quote carries its language")
    else:
        check(
            not quotes(html) and ELSEWHERE in html and names(html, QUOTED_RESPONSE),
            "without Semantic MediaWiki to read the words, the view links to the proposal instead",
        )
    check(
        "ext-benangmerah-flags" not in html
        and "Contoh_judul_templat" not in html
        and "No text in any language" not in html,
        "a reader sees no list of flagged proposals and no reason",
    )
    check("wpEditToken" not in html, "readers get no curator controls")
    _, _, curated = curator.get("index.php", title=f"Special:BenangMerah/{EXAMPLE}", uselang="en")
    check(
        "WikithonResponse:Contoh_judul_templat" in curated and "No text in any language" in curated,
        "a curator sees the flagged response with its reason",
    )
    check("ext.benangMerah.styles" in html, "the result view asks for the extension's styles")

    status, _, css = anon.get(
        "load.php", modules="ext.benangMerah.styles", only="styles", lang="en", skin="vector-2022"
    )
    check(
        status == 200
        and ".ext-benangmerah-group" in css
        and ".cdx-info-chip" in css
        and "Exception" not in css,
        "ResourceLoader serves the extension's styles with the Codex components they use",
    )

    status, _, html = anon.get("index.php", title=f"Special:BenangMerah/{EXAMPLE}", uselang="id")
    check(
        status == 200 and "Ringkasan" in html and "Dengan kata-kata mereka sendiri" in html,
        "the result view speaks Indonesian with uselang=id",
    )
    check(
        "Kepaduan adalah seberapa dekat usulan-usulan sebuah kelompok" in html
        and "Ambang batas pengelompokan hasil ini" not in html,
        "the line on cohesion speaks Indonesian, and names no threshold for a result that gives"
        " none",
    )
    _, _, html = curator.get("index.php", title=f"Special:BenangMerah/{EXAMPLE}", uselang="id")
    engine_note = html.find(
        'Catatan mesin sendiri, dalam bahasa Inggris:</span> <bdi lang="en">No text in any language'
    )
    check(
        0 < html.find("Tidak ada teks dalam bahasa apa pun") < engine_note,
        "a flag's reasons are in Indonesian, and the engine's own note, which is in English only,"
        " follows them, labelled and marked as English",
    )

    status, _, _ = anon.get("index.php", title="Special:BenangMerah/Wikithon:Tidak_Ada")
    check(status == 404, "a Wikithon without a result answers 404")

    # The result page shows the groups, and counts what its reader may see,
    # but never quotes anyone.
    status, _, html = anon.get("index.php", title=RESULT_PAGE, uselang="en")
    check(
        status == 200
        and 'class="ext-benangmerah"' in html
        and GROUP_LABEL in html
        and not quotes(html),
        "the result page shows its groups without quoting anyone",
    )
    # What it stores are pointers to proposals, never their words.
    for title in (RESULT_PAGE, SYNTHETIC_RESULT_PAGE):
        stored = latest_revision(anon, title)
        status, _, raw = anon.get("index.php", title=title, action="raw")
        check(
            status == 200 and not words_in(stored["data"]) and not quotes(raw),
            f"{title} points to proposals without their words, in the API and the raw view",
        )


# Where the Help link of Special:BenangMerah and Special:BenangMerahConsent
# leads, by the language of the interface: the curator guide in Indonesian for
# Indonesian and for Javanese, Balinese and Banjar, which fall back to it, and
# in English for English and for French, which has no guide of its own.
GUIDE_EN = "https://github.com/raulilma/benang-merah/blob/main/docs/curator-guide.md"
GUIDE_ID = "https://github.com/raulilma/benang-merah/blob/main/docs/curator-guide.id.md"
GUIDES = {
    "en": GUIDE_EN,
    "id": GUIDE_ID,
    "jv": GUIDE_ID,
    "ban": GUIDE_ID,
    "bjn": GUIDE_ID,
    "fr": GUIDE_EN,
}


def check_help_links(anon: Session, curator: Session) -> None:
    """The Help link at the top of each special page opens the curator guide in
    the reader's language, or in the one that language falls back to."""
    for page, session in (("Special:BenangMerah", anon), ("Special:BenangMerahConsent", curator)):
        found = {}
        for lang in GUIDES:
            _, _, html = session.get("index.php", title=page, uselang=lang)
            tag = re.search(r'<a\b[^>]*\bclass="mw-helplink"[^>]*>', html)
            href = re.search(r'\bhref="([^"]*)"', tag.group(0)) if tag else None
            found[lang] = unescape(href.group(1)) if href else None
        check(
            found == GUIDES,
            f"the Help link of {page} opens the curator guide in Indonesian for Indonesian,"
            " Javanese, Balinese and Banjar, and in English for English and French",
            json.dumps(found),
        )


def check_scroll_boxes(anon: Session) -> None:
    """Each wide table scrolls in its own box, which has a name and takes keyboard focus."""
    # A result page parsed before the boxes existed keeps that HTML in the
    # parser cache until it is parsed again, so parse both again first.
    anon.api(action="purge", titles=f"{RESULT_PAGE}|{SYNTHETIC_RESULT_PAGE}")
    pages = {}
    for what, title, table in (
        ("the list of results", "Special:BenangMerah", "ext-benangmerah-list"),
        ("the example's result page", RESULT_PAGE, "ext-benangmerah-grouptable"),
        ("the synthetic result page", SYNTHETIC_RESULT_PAGE, "ext-benangmerah-grouptable"),
    ):
        for lang in ("en", "id"):
            status, _, html = anon.get("index.php", title=title, uselang=lang)
            problems = scroll_box_problems(html)
            check(
                status == 200 and f"wikitable {table}" in html and not problems,
                f"{what} ({lang}): its wide table scrolls in a named box that takes focus",
                "; ".join(problems),
            )
            check(
                "ext.benangMerah.scroll" in html,
                f"{what} ({lang}) loads the script that keeps the tab stop only while the box"
                " scrolls",
            )
            pages[table] = html

    # The check must be able to fail: take the role, the tab stop or the
    # name away from the box, point its name at nothing, or drop the box.
    listing, result = pages["ext-benangmerah-list"], pages["ext-benangmerah-grouptable"]
    broken = {
        "the box has no role": box_without(listing, "role"),
        "the box is not a tab stop": box_without(listing, "tabindex"),
        "the box has no aria-labelledby": box_without(listing, "aria-labelledby"),
        "the box takes its name from a missing id": re.sub(
            r"\bid=[\"']?ext-benangmerah-list-caption\b[\"']?",
            'id="ext-benangmerah-elsewhere"',
            listing,
            count=1,
        ),
        "the table has no box": SCROLL_BOX.sub("<div>", listing, count=1),
        "the box on a result page has no aria-label": box_without(result, "aria-label"),
    }
    for how, html in broken.items():
        check(bool(scroll_box_problems(html)), f"the scroll box check fails when {how}")


def check_curation(base: str, mw: Path, credentials: dict[str, str]) -> None:
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])

    # Start from a known state, so a second run counts the same checks: g1 is
    # not a priority.
    revision = latest_revision(curator, RESULT_PAGE)
    if group(revision, "g1")["curation"].get("priority"):
        answer = curator.api(
            action="benangmerah",
            wikithon=EXAMPLE,
            op="clearpriority",
            group="g1",
            token=curator.token(),
        )
        if answer.get("benangmerah", {}).get("result") != "Success":
            raise SystemExit(f"FAILED: could not clear an earlier priority mark: {answer}")
    run_maintenance(mw, "runJobs")
    anon = Session(base)
    _, _, html = anon.get("index.php", title=ISSUE_PAGE)
    check("No group is marked as a priority yet." in html, "the issue page shows no priority group")

    # The label form has a field in the wiki's language (English here),
    # Indonesian, English, and the curator's language when MediaWiki knows it.
    fields: dict[str, set[str]] = {}
    for lang in ("en", "jv", "qqx"):
        _, _, html = curator.get(
            "index.php", title=f"Special:BenangMerah/{EXAMPLE}", uselang=lang, **{"bm-group": "g1"}
        )
        label = form_for(html, "rename", "g1")
        fields[lang] = {
            name[len("bm-label[") : -1]
            for name in (label["fields"] if label else {})
            if name.startswith("bm-label[")
        }
    check(
        fields["en"] >= {"en", "id"}
        and fields["jv"] >= {"en", "id", "jv"}
        and "jv" not in fields["en"]
        and "qqx" not in fields["qqx"],
        "the label form offers the wiki's language, Indonesian, English and the curator's own"
        " language, but no field for a code that is not a language",
        json.dumps({k: sorted(v) for k, v in fields.items()}),
    )

    # A decision through the form on Special:BenangMerah.
    status, _, html = curator.get("index.php", title=f"Special:BenangMerah/{EXAMPLE}", uselang="en")
    review = next(
        f
        for f in forms_of(html)
        if "ext-benangmerah-form--review" in f["attrs"].get("class", "")
        and f["fields"].get("bm-group") == "g1"
    )
    check(
        ("bm-op", "setpriority") in review["buttons"], "a curator sees the priority button for g1"
    )
    check(
        review["fields"].get("wpEditToken", "") not in ("", "+\\"),
        "the form carries the curator's CSRF token",
    )
    before = latest_revision(curator, RESULT_PAGE)
    action = urllib.parse.urljoin(base + "/", review["attrs"]["action"])
    status, final_url, html = curator.post(
        action[len(base) + 1 :], {**review["fields"], "bm-op": "setpriority"}
    )
    after = latest_revision(curator, RESULT_PAGE)
    check(status == 200 and "bm-saved=" in final_url, "the form action saves and redirects back")
    check(after["revid"] > before["revid"], "the form action made a new revision")
    check(
        after["comment"] == "Benang Merah: marked group g1 as a priority",
        "the edit summary says what changed",
    )
    check(after["user"] == credentials["CURATOR_USER"], "the revision is by the curator")
    check("benangmerah-curation" in after["tags"], "the revision is tagged benangmerah-curation")
    check(
        group(after, "g1")["curation"]["priority"] is True, "g1 is a priority in the saved result"
    )
    saved = section(html, "g1")
    check(
        "Saved, with the edit summary" in saved and 'role="status"' in saved,
        "the result view confirms the save as a status, in the group it acted on, where the page"
        " opens",
    )

    # The page that embeds the result is made again at each view, so the embed
    # follows at once, before any job runs.
    _, _, html = anon.get("index.php", title=ISSUE_PAGE)
    embed = html[html.find("ext-benangmerah-embed-list") :]
    check(GROUP_LABEL in embed, "the issue page shows g1 at once after the curator's decision")
    check(
        "no-store" in cache_control(anon, ISSUE_PAGE)
        and "no-store" in cache_control(anon, RESULT_PAGE),
        "the page that embeds the result and the result page tell browsers and caches not to keep"
        " them",
    )

    # A decision through the API, then undone like any edit.
    note = f"Smoke test note {int(time.time())}"
    answer = curator.api(
        action="benangmerah",
        wikithon=EXAMPLE,
        op="note",
        group="g1",
        note=note,
        baserevid=str(after["revid"]),
        token=curator.token(),
    )["benangmerah"]
    noted = latest_revision(curator, RESULT_PAGE)
    check(
        answer["result"] == "Success" and answer["newrevid"] == noted["revid"],
        "the API saves a note",
    )
    check(answer["oldrevid"] == after["revid"], "the API reports the revision it changed")
    check(
        noted["comment"].startswith("Benang Merah:") and "note" in noted["comment"],
        "the note has an edit summary",
    )
    check(group(noted, "g1")["curation"]["note"] == note, "the note is in the saved result")

    answer = curator.api(
        action="benangmerah",
        wikithon=EXAMPLE,
        op="confirm",
        group="g1",
        baserevid=str(after["revid"]),
        token=curator.token(),
    )
    codes = [error["code"] for error in answer.get("errors", [])]
    check(
        "benangmerah-error-conflict" in codes,
        "a decision based on an old revision is refused as a conflict",
    )

    answer = curator.api(
        action="edit", title=RESULT_PAGE, undo=str(noted["revid"]), token=curator.token()
    )
    undone = latest_revision(curator, RESULT_PAGE)
    check(answer.get("edit", {}).get("result") == "Success", "the note can be undone like any edit")
    check(
        group(undone, "g1")["curation"].get("note") == group(after, "g1")["curation"].get("note"),
        "undo brings back the earlier result",
    )

    answer = curator.api(action="benangmerah", wikithon=EXAMPLE, op="confirm", group="g1")
    check(
        any(error["code"] in ("missingparam", "notoken") for error in answer.get("errors", [])),
        "the API refuses a call without a token",
    )
    reader = Session(base)
    answer = reader.api(
        action="benangmerah", wikithon=EXAMPLE, op="confirm", group="g1", token=reader.token()
    )
    check(
        any(error["code"] == "benangmerah-error-permission" for error in answer.get("errors", [])),
        "the API refuses a reader without the curator right",
    )
    check(
        latest_revision(curator, RESULT_PAGE)["revid"] == undone["revid"],
        "refused calls changed nothing",
    )


# Synthetic labels for g1: one word in Balinese script, and the same word in Latin letters.
BALI_LABEL = "\u1b27\u1b17\u1b44\u1b2d\u1b38\u1b17\u1b38"
LATIN_BALINESE_LABEL = "pangrungu"


def check_script_labels(base: str, credentials: dict[str, str]) -> None:
    """A label in a language code with a script, ban-bali, is saved and shown.

    MediaWiki falls back from ban-bali to ban and from ban to id, so a reader of
    Balinese script sees the label in Balinese script, otherwise the Latin
    Balinese one, otherwise the Indonesian one. The result is put back as it was.
    """
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    special = f"Special:BenangMerah/{EXAMPLE}"

    def shown(lang: str) -> tuple[str, str] | None:
        """The language and text of the label that heads g1's card for a reader of ``lang``."""
        _, _, html = curator.get("index.php", title=special, uselang=lang)
        head = r'<h3 id="ext-benangmerah-g1-label"><span lang="([^"]*)" dir="auto">([^<]*)</span>'
        found = re.search(head, html)
        return (found.group(1), unescape(found.group(2))) if found else None

    def rename(lang: str, label: str) -> None:
        answer = curator.api(
            action="benangmerah",
            wikithon=EXAMPLE,
            op="rename",
            group="g1",
            lang=lang,
            label=label,
            token=curator.token(),
        )
        if answer.get("benangmerah", {}).get("result") != "Success":
            raise SystemExit(f"FAILED: could not set the {lang} label of g1: {answer}")

    # Start from a known state, so a second run counts the same checks.
    for lang in ("ban-bali", "ban"):
        if lang in group(latest_revision(curator, RESULT_PAGE), "g1")["label"]["text"]:
            rename(lang, "")
    start = latest_revision(curator, RESULT_PAGE)
    indonesian = group(start, "g1")["label"]["text"]["id"]

    seen = shown("ban-bali")
    check(
        seen == ("id", indonesian),
        "a reader of Balinese script sees the Indonesian label when there is no Balinese one",
        repr(seen),
    )

    # The label form offers a field in the curator's language, ban-bali.
    _, _, html = curator.get("index.php", title=special, uselang="ban-bali", **{"bm-group": "g1"})
    form = form_for(html, "rename", "g1") or {"fields": {}}
    check(
        "bm-label[ban-bali]" in form["fields"],
        "the label form offers a field in Balinese script to a curator who reads it",
        json.dumps(sorted(form["fields"])),
    )
    status, final_url, _ = submit(curator, base, form, **{"bm-label[ban-bali]": BALI_LABEL})
    saved = group(latest_revision(curator, RESULT_PAGE), "g1")["label"]["text"]
    check(
        status == 200
        and "bm-saved=" in final_url
        and saved.get("ban-bali") == BALI_LABEL
        and saved.get("id") == indonesian,
        "the form saves the label in Balinese script under ban-bali, next to the Indonesian one",
        json.dumps(saved, ensure_ascii=False),
    )
    seen, english = shown("ban-bali"), shown("en")
    check(
        seen == ("ban-bali", BALI_LABEL) and english == ("id", indonesian),
        "a reader of Balinese script sees that label, and a reader of English the Indonesian one",
        repr((seen, english)),
    )
    _, _, html = curator.get("index.php", title=special, uselang="en", **{"bm-group": "g1"})
    check(
        "Label in Balinese (ban-bali)" in html,
        "the label form names the language of that field with its script code",
    )

    # Without a label in Balinese script, the Latin Balinese one comes first.
    rename("ban", LATIN_BALINESE_LABEL)
    rename("ban-bali", "")
    seen = shown("ban-bali")
    check(
        seen == ("ban", LATIN_BALINESE_LABEL),
        "a reader of Balinese script sees the Latin Balinese label when there is no Balinese one",
        repr(seen),
    )

    # Put the result back as it was.
    last = latest_revision(curator, RESULT_PAGE)
    answer = curator.api(
        action="edit",
        title=RESULT_PAGE,
        undo=str(last["revid"]),
        undoafter=str(start["revid"]),
        token=curator.token(),
    )
    check(
        answer.get("edit", {}).get("result") == "Success"
        and latest_revision(curator, RESULT_PAGE)["data"] == start["data"],
        "undo puts the result back as it was before the labels in Balinese",
    )


def check_merge(base: str, root: Path, work: Path, credentials: dict[str, str]) -> None:
    """Merge two groups of the engine's result and undo it, through the forms."""
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    anon = Session(base)
    path = f"Special:BenangMerah/{SYNTHETIC}"

    # Start from a known state, so a second run counts the same checks: no
    # group of this result is merged.
    for entry in latest_revision(curator, SYNTHETIC_RESULT_PAGE)["data"]["groups"]:
        if status_of(entry) == "merged":
            answer = curator.api(
                action="benangmerah",
                wikithon=SYNTHETIC,
                op="unmerge",
                group=entry["id"],
                token=curator.token(),
            )
            if answer.get("benangmerah", {}).get("result") != "Success":
                raise SystemExit(f"FAILED: could not undo an earlier merge: {answer}")

    before = latest_revision(curator, SYNTHETIC_RESULT_PAGE)
    data = before["data"]
    engine = json.loads((work / "synthetic.clusters.json").read_text(encoding="utf-8"))
    imported = curator.api(
        action="query", prop="revisions", titles=SYNTHETIC_RESULT_PAGE, rvdir="newer", rvlimit="1"
    )["query"]["pages"][0]["revisions"][0]
    unique = engine["summary"]["responses_unique"]
    check(
        imported["comment"].startswith("Benang Merah: imported a grouping result (")
        and f" {unique} unique voice{'' if unique == 1 else 's'}, " in imported["comment"]
        and re.search(
            r"made on \d\d:\d\d, \d+ \w+ \d{4} \(UTC\) by Benang Merah ", imported["comment"]
        )
        is not None,
        "the import's edit summary counts in words and gives the date the result was made, in UTC",
        imported["comment"],
    )
    check(
        {g["id"]: g["members"] for g in data["groups"]}
        == {g["id"]: g["members"] for g in engine["groups"]}
        and data["summary"] == engine["summary"],
        "the wiki holds the groups and counts the engine wrote for the synthetic Wikithon",
    )
    check(
        any(engine.get("neighbours", {}).values())
        and data.get("neighbours") == engine["neighbours"]
        and all(
            set(pointer) == {"response_id", "lang", "similarity"}
            for pointers in data["neighbours"].values()
            for pointer in pointers
        ),
        "the wiki keeps the closest proposals in other languages the engine found, as pointers",
    )
    check(
        bool(engine.get("glosses")) and "glosses" not in data,
        "the wiki leaves out the engine's dictionary glosses, which repeat proposals' words",
    )
    placed = (
        [member for g in data["groups"] for member in g["members"]]
        + [u["response_id"] for u in data["unique"]]
        + [f["response_id"] for f in data["flags"] if "empty" in f["reasons"]]
    )
    source = [r["id"] for r in read_jsonl(root / "data/synthetic/responses.jsonl")]
    check(
        sorted(placed) == sorted(source) and data["summary"]["responses_total"] == len(source),
        f"the engine's result places each of the {len(source)} synthetic responses exactly once",
    )
    groups = [g for g in data["groups"] if status_of(g) != "merged"]
    check(len(groups) >= 2, f"the engine made {len(groups)} groups, so two can be merged")
    status, _, html = anon.get("index.php", title=path, uselang="en")
    check(
        status == 200 and all(section(html, g["id"]) for g in groups),
        "the result view shows every group of the engine's result",
    )
    # A group says who gave its label only when it has one: one that the engine
    # left without, such as a group of two, shows by its plain name alone.
    sources = ("label suggested by the engine", "label set by a curator")
    controls = dict.fromkeys(map(ord, DIRECTION_CONTROLS))
    named = {
        g["id"]: any(
            isinstance(text, str) and text.translate(controls).strip()
            for text in g.get("label", {}).get("text", {}).values()
        )
        for g in groups
    }
    unnamed = [gid for gid, has_label in named.items() if not has_label]
    check(
        bool(unnamed)
        and all(
            any(source in section(html, gid) for source in sources) == has_label
            for gid, has_label in named.items()
        ),
        f"a group says who gave its label only when it has one, not {', '.join(unnamed[:3])},"
        " which have none",
    )
    check(
        "Cohesion is how close the proposals of a group are, on average, to the centre" in html
        and "It is a hint, not a score or a percentage." in html
        and "The grouping threshold of this result, " in html
        and ", is for the similarity between proposals, not for cohesion." in html,
        "a line above the groups says what cohesion measures, and that the result's grouping"
        " threshold is for the similarity between proposals, not for cohesion",
    )

    # Merge the smallest group into the largest, as a curator would: the
    # group's controls link to a page with the merge form. The engine lists
    # groups from largest to smallest.
    target, merged_id = groups[0]["id"], groups[-1]["id"]
    _, _, html = curator.get("index.php", title=path, uselang="en", **{"bm-group": merged_id})
    href = link(html, f"Merge group {merged_id} into another group")
    check(
        href is not None and 'name="bm-into"' not in html,
        f"the controls of {merged_id} link to a merge page, and the result view has no merge menu",
    )
    status, _, html = follow(curator, base, href)
    merge = form_for(html, "merge", merged_id)
    menu = merge["menus"].get("bm-into", []) if merge else []
    check(
        status == 200
        and menu[:1] == [""]
        and sorted(menu[1:])
        == sorted(g["id"] for g in groups if g["id"] != merged_id and status_of(g) != "rejected")
        and re.search(r'<select\b[^>]*\bname="bm-into"[^>]*\brequired', html) is not None,
        f"the merge page of {merged_id} has one required menu of every other group,"
        " with an empty first choice",
    )
    # The page links to the group's proposals, to read them again before merging.
    found = re.search(
        rf'<a href="([^"]*)"[^>]*>All (\d+) proposals? of group {re.escape(merged_id)}</a>', html
    )
    described = re.search(r'<p class="ext-benangmerah-merge-group">(.*?)</p>', html, re.DOTALL)
    status, _, listed = follow(curator, base, unescape(found.group(1)) if found else None)
    check(
        found is not None
        and described is not None
        and f"({found.group(2)} proposal" in described.group(1)
        and status == 200
        and form_for(listed, "move", merged_id) is not None,
        f"the merge page of {merged_id} links to the page of all its proposals, as many as it"
        " says the group has",
    )
    # An option holds text only, so a label in it is isolated from the words
    # around it, as dir="auto" would: U+2068 before it, U+2069 after it.
    labelled = [
        text
        for gid, text in re.findall(r'<option value="(g\d+)">(.*?)</option>', html)
        if gid in {g["id"] for g in groups if any(g["label"]["text"].values())}
    ]
    check(
        bool(labelled) and all(re.search(": \u2068[^\u2069]+\u2069 [(]", t) for t in labelled),
        "each label in the merge menu is isolated from the words around it",
        "; ".join(labelled[:2]),
    )
    assert merge is not None
    status, _, html = submit(curator, base, merge, **{"bm-into": ""})
    check(
        status == 200
        and f"Choose the group that group {merged_id} should be merged into." in html
        and form_for(html, "merge", merged_id) is not None
        and latest_revision(curator, SYNTHETIC_RESULT_PAGE)["revid"] == before["revid"],
        "a merge without a chosen group saves nothing, and the merge page says why",
    )
    status, final_url, html = submit(curator, base, merge, **{"bm-into": target})
    merged = latest_revision(curator, SYNTHETIC_RESULT_PAGE)
    check(
        status == 200
        and "bm-saved=" in final_url
        and f"bm-group={target}" in final_url
        and merged["revid"] > before["revid"],
        f"merging {merged_id} into {target} saves a new revision and shows the group it joined",
    )
    check(
        merged["comment"] == f"Benang Merah: merged group {merged_id} into group {target}"
        and merged["user"] == credentials["CURATOR_USER"]
        and "benangmerah-curation" in merged["tags"],
        "the merge is by the curator, with its edit summary and tag",
    )
    curation = group(merged, merged_id)["curation"]
    check(
        curation.get("status") == "merged" and curation.get("merged_into") == target,
        "the merged group points at the group it joined",
    )

    def without(document: dict, group_id: str) -> dict:
        """The document without one group's curation."""
        copy = json.loads(json.dumps(document))
        for entry in copy["groups"]:
            if entry["id"] == group_id:
                entry.pop("curation", None)
        return copy

    check(
        without(merged["data"], merged_id) == without(data, merged_id),
        "nothing else changed: every group keeps its members, and the counts stay",
    )
    _, _, html = anon.get("index.php", title=path, uselang="en")
    joined = section(html, target)
    size = group(merged, target)["size"] + group(merged, merged_id)["size"]
    check(
        not section(html, merged_id)
        and 'class="ext-benangmerah-merged"' in joined
        and re.search(rf"Group {re.escape(merged_id)}[,( ]", joined) is not None
        and f"<li>{size} proposals</li>" in joined,
        "readers see the merged group inside the one it joined, which counts both",
    )

    # Undo merge, next to the merged group.
    _, _, html = curator.get("index.php", title=path, uselang="en")
    undo = form_for(html, "unmerge", merged_id)
    check(
        undo is not None and ("bm-op", "unmerge") in undo["buttons"],
        "the curator sees Undo merge next to the merged group",
    )
    # A person who uses speech input says what they see, so the name a screen
    # reader gets begins with the button's text (WCAG 2.5.3, Label in Name).
    check(
        re.search(
            rf'<button\b[^>]*\baria-label="Undo merge of group {re.escape(merged_id)}"[^>]*>'
            r"Undo merge</button>",
            html,
        )
        is not None,
        "the Undo merge button's accessible name begins with its text and names the group",
    )
    assert undo is not None
    status, final_url, html = submit(curator, base, undo, **{"bm-op": "unmerge"})
    undone = latest_revision(curator, SYNTHETIC_RESULT_PAGE)
    check(
        status == 200
        and "bm-saved=" in final_url
        and undone["revid"] > merged["revid"]
        and undone["comment"]
        == f"Benang Merah: undid the merge of group {merged_id} into group {target}"
        and "benangmerah-curation" in undone["tags"],
        "Undo merge saves a new revision with its edit summary and tag",
    )
    check(undone["data"] == data, "after Undo merge the result is exactly as before the merge")
    _, _, html = anon.get("index.php", title=path, uselang="en")
    check(
        section(html, merged_id) and 'class="ext-benangmerah-merged"' not in html,
        "readers see the group on its own again",
    )


def check_pointers_only(
    base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str]
) -> None:
    """However a result arrives, the wiki keeps pointers to proposals and none of their words."""
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])

    example = json.loads((root / "docs/examples/clusters.json").read_text(encoding="utf-8"))
    stored = latest_revision(curator, RESULT_PAGE)
    check(
        bool(words_in(example)) and not words_in(stored["data"]),
        "importClusters.php saved the pointers of the engine's file and left the words out",
    )

    # An edit that copies the words back in is refused.
    data = json.loads(json.dumps(stored["data"]))
    data["groups"][0]["representatives"][0]["text"] = QUOTED_WORDS
    answer = curator.api(
        action="edit",
        title=RESULT_PAGE,
        text=json.dumps(data, ensure_ascii=False, indent="\t"),
        summary="Smoke test: copy a proposal's words into the result",
        token=curator.token(),
    )
    codes = [str(error.get("code")) for error in answer.get("errors", [])]
    check(
        "benangmerah-validation-words" in codes
        and latest_revision(curator, RESULT_PAGE)["revid"] == stored["revid"],
        "an edit that copies a proposal's words into a result page is refused",
        ", ".join(codes),
    )

    # A script that stores revisions without the checks on save is refused too:
    # the content model itself does not take words.
    folder = work / "smoke-text-files"
    folder.mkdir(exist_ok=True)
    text_file = folder / f"{EXAMPLE}.json"
    text_file.write_text(json.dumps(example, ensure_ascii=False), encoding="utf-8")
    done = subprocess.run(
        [
            "php",
            "maintenance/run.php",
            "importTextFiles",
            "--prefix=BenangMerah:",
            "--overwrite",
            str(text_file),
        ],
        cwd=mw,
        capture_output=True,
        text=True,
        check=False,
    )
    text_file.unlink()
    folder.rmdir()
    said = done.stdout + done.stderr
    check(
        done.returncode != 0
        and "is not valid" in said
        and latest_revision(curator, RESULT_PAGE)["revid"] == stored["revid"],
        "importTextFiles.php, which skips the checks on save, cannot store the words either",
        said[-400:],
    )

    # An XML import skips the checks on save, so the words are dropped on the way in,
    # wherever they are, even next to a pointer to a neighbour.
    imported = json.loads(json.dumps(example))
    imported["wikithon"]["id"] = IMPORTED_WIKITHON
    first, second = imported["groups"][0]["members"][:2]
    imported["neighbours"] = {
        first: [{"response_id": second, "lang": "id", "similarity": 0.5, "text": QUOTED_WORDS}],
        second: [],
    }
    dump = work / "smoke-import.xml"
    dump.write_text(
        result_dump(
            [(IMPORTED_PAGE, imported)], "Smoke test: a result that still quotes proposals"
        ),
        encoding="utf-8",
    )
    run_maintenance(mw, "importDump", "--username-prefix=smoke", str(dump))
    dump.unlink()
    revision = latest_revision(admin, IMPORTED_PAGE)
    expected = json.loads(json.dumps(imported))
    for entry in expected["groups"]:
        for excerpt in entry["representatives"]:
            excerpt.pop("text", None)
            excerpt.pop("gloss", None)
    for excerpt in expected["unique"]:
        excerpt.pop("text", None)
        excerpt.pop("gloss", None)
    expected["neighbours"][first][0].pop("text")
    check(
        revision["data"] == expected and not quotes(revision["slots"]["main"]["content"]),
        "an XML import keeps a result's pointers and drops the proposals' words",
    )
    answer = admin.api(
        action="delete", title=IMPORTED_PAGE, reason="Smoke test: clean up", token=admin.token()
    )
    if "delete" not in answer:
        raise SystemExit(f"FAILED: could not delete {IMPORTED_PAGE}: {answer}")


def check_withdrawal(
    base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str], smw: bool
) -> None:
    """A quoted proposal that is opted out, or whose page is deleted, is withdrawn at
    once: no view quotes, names or counts it. So it is for a result that names the
    page and revision of each proposal, of which the views keep which proposals are
    used: a change to a proposal's page drops what they keep of every result that
    names it. A proposal that was opted out stays withdrawn when someone other than
    its author takes that off again, until a curator records its author's consent."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    anon = Session(base)
    path = f"Special:BenangMerah/{EXAMPLE}"
    # The embed lists g1 while it is a priority, as check_curation leaves it.
    if not group(latest_revision(curator, RESULT_PAGE), "g1")["curation"].get("priority"):
        set_priority(curator, EXAMPLE)
    # The example result again, with the page and revision of each proposal, and a
    # page that embeds it.
    import_result(mw, root, work, CACHED_WIKITHON, {}, pinned_to(admin, *EXAMPLE_PROPOSALS))
    set_priority(curator, CACHED_WIKITHON)
    edit = admin.api(
        action="edit",
        title=CACHED_EMBED_PAGE,
        text=f"{{{{#benangmerah:{CACHED_WIKITHON}}}}}",
        summary="Smoke test: embed a result that names its proposals' pages",
        token=admin.token(),
    )
    if edit.get("edit", {}).get("result") != "Success":
        raise SystemExit(f"FAILED: could not embed {CACHED_WIKITHON}: {edit}")
    _, _, html = anon.get("index.php", title=f"Special:BenangMerah/{CACHED_WIKITHON}", uselang="en")
    cached_page = page_info(admin, CACHED_RESULT_PAGE)[0]["pageid"]
    check(
        stats(html).get("Proposals") == "3" and kept_decisions(work, cached_page),
        "the views keep which proposals of a result that names their pages and revisions"
        " are used, in the object cache",
        ", ".join(kept_decisions(work)),
    )
    # A maintenance script, as a job runner, keeps nothing it decides, since what
    # Approved Revs and FlaggedRevs read of a page's review lasts as long as their
    # process does; a web request keeps it again.
    forget_decisions(work)
    run_maintenance(mw, "refreshLinks", str(cached_page), "-e", str(cached_page))
    kept_by_script = kept_decisions(work, cached_page)
    anon.get("index.php", title=f"Special:BenangMerah/{CACHED_WIKITHON}", uselang="en")
    check(
        not kept_by_script and kept_decisions(work, cached_page),
        "refreshLinks.php makes the result page again and keeps nothing it decides,"
        " and the next view keeps it again",
        ", ".join(kept_by_script),
    )
    # The object cache keeps the time of a purge in whole seconds, so what a view
    # kept just before a purge, in the same second, could pass for what it kept
    # after (#263).
    views, errors = views_across_a_purge(mw, CACHED_RESULT_PAGE)
    check(
        views == [["first"], ["second"], ["third"], ["third"]],
        "a view 40 ms after another kept, with a purge between them in the same second,"
        " decides again; once the purge holds nothing off, a view keeps and the next uses it",
        json.dumps(views) + errors[-400:],
    )
    # MediaWiki can run jobs at the end of a web request ($wgJobRunRate), in that
    # request. Such a job keeps what it decides, as a view does, while the request
    # is young, and keeps nothing once the request has run for 9 seconds (#258).
    for delay, said in (
        (
            0,
            "a refreshLinks job that MediaWiki runs at the end of a web request makes"
            " the result page again and keeps what it decides, as a view does",
        ),
        (
            10,
            "the same job at the end of a web request that began 10 seconds before"
            " keeps nothing it decides",
        ),
    ):
        run_maintenance(mw, "runJobs")
        forget_decisions(work)
        queued = queue_refresh_links(mw, CACHED_RESULT_PAGE)
        with jobs_at_the_end_of_requests(work, delay):
            anon.get("index.php", title="Special:BlankPage")
        # The development server takes the next request once the last one ended,
        # with the job at its end.
        anon.get("api.php", action="query", meta="siteinfo", format="json")
        waiting = jobs_waiting(mw)
        kept = kept_decisions(work, cached_page)
        check(
            queued == 1 and waiting == 0 and bool(kept) == (delay == 0),
            said,
            f"{queued} job(s) queued, {waiting} left after the request, kept: {kept}",
        )

    def view(lang: str = "en") -> str:
        status, _, html = anon.get("index.php", title=path, uselang=lang)
        if status != 200:
            raise SystemExit(f"FAILED: {path} answered {status}")
        return html

    def counted(when: str, html: str, total: int, size: int) -> None:
        """The result view, the result page and the embed count the proposals
        that may be shown: the example's three, or two without the quoted one.
        So do those of the result that names its proposals' pages, at once."""
        proposals = f"{size} proposal{'' if size == 1 else 's'}"
        for wikithon, result_page, embed_page, what in (
            (EXAMPLE, RESULT_PAGE, ISSUE_PAGE, ""),
            (CACHED_WIKITHON, CACHED_RESULT_PAGE, CACHED_EMBED_PAGE, " of the pinned result"),
        ):
            if wikithon != EXAMPLE:
                _, _, html = anon.get(
                    "index.php", title=f"Special:BenangMerah/{wikithon}", uselang="en"
                )
            _, _, page = anon.get("index.php", title=result_page, uselang="en")
            _, _, issue = anon.get("index.php", title=embed_page, uselang="en")
            check(
                stats(html).get("Proposals") == str(total)
                and stats(html).get("In a group") == str(size)
                and f"<li>{proposals}</li>" in section(html, "g1")
                and f"All {proposals} in this group" in section(html, "g1")
                and stats(page).get("Proposals") == str(total)
                and [facts.split(":")[0] for facts in embed_facts(issue)] == [proposals],
                f"{when}, the result view, the result page and the embed{what} count"
                f" {total} proposals, {size} of them in g1",
                json.dumps([stats(html), stats(page), embed_facts(issue)]),
            )
            # The words the engine took from the proposals of g1: its label and keywords.
            card = section(html, "g1")
            words = {
                "the label on the result view": "label suggested by the engine" in card,
                "the keywords": "ext-benangmerah-keywords" in card,
                "the label on the result page": GROUP_LABEL in page,
                "the label in the embed": GROUP_LABEL in issue,
            }
            check(
                set(words.values()) == {size > 1} and (size > 1 or GROUP_LABEL not in html),
                f"{when}, they show the words the engine took from g1{what}"
                if size > 1
                else f"{when}, none of them shows the words the engine took from g1{what}, as only"
                " one of its proposals is left",
                json.dumps(words),
            )

    def shown(when: str) -> None:
        html = view()
        counted(when, html, 3, 2)
        if smw:
            check(
                QUOTED_WORDS in html and QUOTED_GLOSS in html and names(html, QUOTED_RESPONSE),
                f"{when}, Special:BenangMerah quotes the proposal again, from its page",
            )
        else:
            check(
                not quotes(html) and ELSEWHERE in html and names(html, QUOTED_RESPONSE),
                f"{when}, Special:BenangMerah links to the proposal again",
            )

    def withdrawn(when: str) -> None:
        html = view()
        check(
            WITHDRAWN in html and not quotes(html) and not names(html, QUOTED_RESPONSE),
            f"{when}, Special:BenangMerah says the proposal was withdrawn, "
            "without its words or its name",
        )
        counted(when, html, 2, 1)
        _, _, curated = curator.get("index.php", title=path, uselang="en")
        form = form_for(curated, "rename", "g1")
        check(
            form is not None
            and not any(v for k, v in form["fields"].items() if k.startswith("bm-label["))
            and GROUP_LABEL not in curated,
            f"{when}, nor does a curator's form offer them as a label of their own",
            json.dumps(form["fields"] if form else None, ensure_ascii=False)[:300],
        )
        # A curator decision now makes a new revision; neither it, its diff, the
        # raw page nor any API answer carries the words.
        before = latest_revision(curator, RESULT_PAGE)
        answer = curator.api(
            action="benangmerah",
            wikithon=EXAMPLE,
            op="note",
            group="g1",
            note=f"Smoke test: {when}",
            baserevid=str(before["revid"]),
            token=curator.token(),
        )
        after = latest_revision(curator, RESULT_PAGE)
        compared = curator.api(
            action="compare", fromrev=str(before["revid"]), torev=str(after["revid"])
        )
        _, _, diff = anon.get(
            "index.php", title=RESULT_PAGE, diff=str(after["revid"]), oldid=str(before["revid"])
        )
        _, _, raw = anon.get("index.php", title=RESULT_PAGE, action="raw")
        parsed = anon.api(action="parse", page=RESULT_PAGE, prop="text")
        _, _, issue = anon.get("index.php", title=ISSUE_PAGE, uselang="en")
        texts = {
            "the new revision": after["slots"]["main"]["content"],
            "action=benangmerah": json.dumps(answer, ensure_ascii=False),
            "action=compare": json.dumps(compared, ensure_ascii=False),
            "the diff page": diff,
            "the raw page": raw,
            "action=parse": json.dumps(parsed, ensure_ascii=False),
            "the issue page with {{#benangmerah:}}": issue,
        }
        carried = [what for what, text in texts.items() if quotes(text)]
        check(
            answer.get("benangmerah", {}).get("result") == "Success"
            and after["revid"] > before["revid"]
            and not words_in(after["data"])
            and not carried,
            f"{when}, no new revision, diff, raw view, embed or API answer carries the words",
            ", ".join(carried),
        )
        undone = curator.api(
            action="edit",
            title=RESULT_PAGE,
            undo=str(after["revid"]),
            summary="Smoke test: take the note back",
            token=curator.token(),
        )
        if undone.get("edit", {}).get("result") != "Success":
            raise SystemExit(f"FAILED: could not take the note back: {undone}")

    # The proposal is opted out, while the object cache refuses each purge of what
    # the views keep, as when its database is busy: the extension logs that, and a
    # job purges again once the object cache takes it. Admin does it, since the
    # example's author is an account of the import, which nobody can log in to.
    size = log_size(work)
    with purges_refused(work):
        edit = admin.api(
            action="edit",
            title=QUOTED_RESPONSE,
            appendtext="\n[[Category:Benang Merah opt-out]]",
            summary="Smoke test: opt out",
            token=admin.token(),
        )["edit"]
        # The development server answers one request at a time, so once it answers
        # this one, the edit's request has done all it does after its answer.
        admin.api(action="query", meta="siteinfo")
    logged = logged_since(work, size)
    ran = json.loads(run_maintenance(mw, "runJobs", f"--type={PURGE_JOB}", "--result=json").stdout)
    check(
        re.search(
            rf"did not take the purge of what the views keep of the results? on pages?"
            rf" [\d, ]*\b{cached_page}\b",
            logged,
        )
        is not None
        and bool(ran.get("jobs"))
        and all(job.get("status") == "ok" for job in ran["jobs"]),
        "when the object cache refuses a purge of what the views keep, the extension logs a"
        " warning, and a job purges it again",
        logged[-300:] + json.dumps(ran)[:300],
    )
    run_maintenance(mw, "runJobs")
    withdrawn("once it is opted out")
    html = view("id")
    check(
        "Usulan ini sudah ditarik" in html and "Semua 1 usulan dalam kelompok ini" in html,
        "the withdrawn note and the count speak Indonesian with uselang=id",
    )
    admin.api(
        action="edit",
        title=QUOTED_RESPONSE,
        undo=str(edit["newrevid"]),
        summary="Smoke test: take the opt-out off",
        token=admin.token(),
    )
    run_maintenance(mw, "runJobs")
    # The yes is on the page again, but its author is not who took the no off.
    withdrawn("and still, once someone other than its author takes the opt-out off")
    _, _, html = curator.post(
        "index.php",
        {
            "title": "Special:BenangMerahConsent",
            "wpPage": QUOTED_RESPONSE,
            "wpRecord": "consent",
            "wpReason": "Smoke test: the author said yes again, outside the wiki",
            "wpEditToken": curator.token(),
        },
    )
    check(
        "ext-benangmerah-consent-saved" in html,
        "a curator records the consent that its author gave outside the wiki",
    )
    shown("once a curator records its author's consent")

    # An admin deletes the proposal, as for safeguarding, then restores it.
    answer = admin.api(
        action="delete",
        title=QUOTED_RESPONSE,
        reason="Smoke test: delete a quoted proposal",
        token=admin.token(),
    )
    check("delete" in answer, "an admin deletes the quoted proposal")
    run_maintenance(mw, "runJobs")
    withdrawn("once its page is deleted")
    answer = admin.api(
        action="undelete",
        title=QUOTED_RESPONSE,
        reason="Smoke test: restore the proposal",
        token=admin.token(),
    )
    check("undelete" in answer, "an admin restores the proposal")
    admin.api(action="purge", titles=QUOTED_RESPONSE, forcelinkupdate="1")
    if smw:
        run_maintenance(mw, "SemanticMediaWiki:rebuildData", f"--page={QUOTED_RESPONSE}")
    run_maintenance(mw, "runJobs")
    shown("once the page is restored")
    delete_pages(admin, CACHED_EMBED_PAGE, CACHED_RESULT_PAGE)

    # Nothing above, nor any import or curator action before it, ever put the
    # words into either result page.
    for title in (RESULT_PAGE, SYNTHETIC_RESULT_PAGE):
        revisions = every_revision(curator, title)
        carrying = [
            str(revision["revid"])
            for revision in revisions
            if quotes(revision["slots"]["main"].get("content", ""))
            or words_in(json.loads(revision["slots"]["main"].get("content") or "{}"))
        ]
        check(
            bool(revisions) and not carrying,
            f"no revision of {title} carries a proposal's words",
            "revisions " + ", ".join(carrying),
        )


def set_priority(curator: Session, wikithon: str) -> None:
    """A curator marks g1 of the Wikithon's result as a priority, so that an embed lists it."""
    answer = curator.api(
        action="benangmerah", wikithon=wikithon, op="setpriority", group="g1", token=curator.token()
    )
    if answer.get("benangmerah", {}).get("result") != "Success":
        raise SystemExit(f"FAILED: could not mark g1 of {wikithon} as a priority: {answer}")


def settle(since: float) -> None:
    """Wait until the views use what they keep of a result imported at this time
    (by time.monotonic()), as every view does a while after an import."""
    time.sleep(max(0.0, since + HOLDOFF_SECONDS + 1 - time.monotonic()))


def forget_decisions(work: Path) -> None:
    """Remove from the development wiki's object cache which proposals of each
    result are used, as the views keep it, so that the next view decides again."""
    path = work / "data" / "wikicache.sqlite"
    with contextlib.closing(sqlite3.connect(path, timeout=30)) as db, db:
        db.execute("DELETE FROM objectcache WHERE keyname LIKE ?", ("%:benangmerah-used:%",))


def kept_decisions(work: Path, page_id: int | None = None) -> list[str]:
    """The keys under which the development wiki keeps which proposals of a
    result are used (see DecisionCache), all of them or those of the result on
    one page, from its object cache, which is in the database."""
    path = work / "data" / "wikicache.sqlite"
    with contextlib.closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as db:
        keys = [
            str(row[0])
            for row in db.execute(
                "SELECT keyname FROM objectcache WHERE keyname LIKE ?", ("%:benangmerah-used:%",)
            )
        ]
    return [key for key in keys if page_id is None or f":benangmerah-used:2:{page_id}:" in key]


def views_across_a_purge(mw: Path, result_page: str) -> tuple[list | None, str]:
    """What DecisionCache gives four views of a result that each keep what they
    decide, on a clock of the smoke test's own and in an object cache of their
    own, in memory, so that nothing the wiki keeps changes. The first view keeps
    what it decides; a purge comes 20 ms later, in the same second, and the
    second view 20 ms after that. Once the purge holds nothing off, the third
    view keeps again, and the fourth, half a second later, uses what it kept.
    What each view decides is its own name, so the answer tells which view
    decided what each of them counts with. Also what eval.php wrote to
    standard error."""
    php = [
        "$bmServices = MediaWiki\\MediaWikiServices::getInstance()",
        "$bmResult = $bmServices->get( 'BenangMerah.WikithonPages' )->loadLatest("
        f" $bmServices->getTitleFactory()->newFromText( '{result_page}' ) )",
        "$bmId = $bmResult->title->getArticleID()",
        "$bmNow = 1000001.40",
        "$bmCache = new Wikimedia\\ObjectCache\\WANObjectCache("
        " [ 'cache' => new Wikimedia\\ObjectCache\\HashBagOStuff() ] )",
        "$bmCache->setMockTime( $bmNow )",
        "$bmDecisions = fn () => new MediaWiki\\Extension\\BenangMerah\\DecisionCache( $bmCache,"
        " $bmServices->get( 'BenangMerah.ReadingIndex' ), $bmServices->getConnectionProvider(),"
        " $bmServices->getJobQueueGroup(),"
        " MediaWiki\\Logger\\LoggerFactory::getInstance( 'BenangMerah' ), 'smoke', true,"
        " microtime( true ) )",
        "$bmView = fn ( string $name ) => $bmDecisions()->getUsed("
        " $bmId, $bmResult->document, fn () => [ $name ] )",
        "$bmViews = [ $bmView( 'first' ) ]",
        "$bmNow = 1000001.42",
        "$bmDecisions()->purgeResults( [ $bmId ] )",
        "MediaWiki\\Deferred\\DeferredUpdates::doUpdates()",
        "$bmNow = 1000001.44",
        "$bmViews[] = $bmView( 'second' )",
        "$bmNow = 1000013.0",
        "$bmViews[] = $bmView( 'third' )",
        "$bmNow = 1000013.5",
        "$bmViews[] = $bmView( 'fourth' )",
        "echo json_encode( $bmViews )",
    ]
    answer = subprocess.run(
        ["php", "maintenance/run.php", "eval"],
        cwd=mw,
        input="\n".join(php) + "\n",
        capture_output=True,
        text=True,
        check=False,
    )
    views = next(
        (json.loads(line) for line in answer.stdout.splitlines() if line.startswith("[")), None
    )
    return views, answer.stderr


def queue_refresh_links(mw: Path, title: str) -> int:
    """Queue a refreshLinks job for one page, as an edit to a template that it
    uses would, and give how many jobs then wait in the queue."""
    php = [
        "$bmServices = MediaWiki\\MediaWikiServices::getInstance()",
        f"$bmTitle = $bmServices->getTitleFactory()->newFromText( '{title}' )",
        "$bmServices->getJobQueueGroup()->push( $bmServices->getJobFactory()->newJob("
        " 'refreshLinks', [ 'namespace' => $bmTitle->getNamespace(),"
        " 'title' => $bmTitle->getDBkey() ] ) )",
    ]
    subprocess.run(
        ["php", "maintenance/run.php", "eval"],
        cwd=mw,
        input="\n".join(php) + "\n",
        capture_output=True,
        text=True,
        check=True,
    )
    return jobs_waiting(mw)


def jobs_waiting(mw: Path) -> int:
    """How many jobs wait in the development wiki's queue."""
    return int(run_maintenance(mw, "showJobs").stdout.strip() or 0)


@contextlib.contextmanager
def jobs_at_the_end_of_requests(work: Path, delay: int) -> Iterator[None]:
    """For a while, MediaWiki runs a job at the end of each web request
    ($wgJobRunRate), in that request, and each web request waits this many
    seconds before MediaWiki starts on it, so that its job runs that long after
    the request began. The settings that decide stay as they were."""
    path = work / CONSENT_SETTINGS
    before = path.read_text(encoding="utf-8") if path.exists() else None
    values = json.loads(before) if before else {}
    values |= {"BenangMerahDevJobRunRate": 1, "BenangMerahDevRequestDelay": delay}
    path.write_text(json.dumps(values), encoding="utf-8")
    try:
        yield
    finally:
        if before is None:
            path.unlink(missing_ok=True)
        else:
            path.write_text(before, encoding="utf-8")


@contextlib.contextmanager
def purges_refused(work: Path) -> Iterator[None]:
    """For a while, the development wiki's object cache refuses each purge of what
    the views keep, as a busy database might: a trigger fails every write of a key
    that, touched, drops what is kept of a result or of every result."""
    path = work / "data" / "wikicache.sqlite"
    triggers = {"smoke_refuse_purge_insert": "INSERT", "smoke_refuse_purge_update": "UPDATE"}
    with contextlib.closing(sqlite3.connect(path, timeout=30)) as db, db:
        for name, event in triggers.items():
            db.execute(
                f"CREATE TRIGGER {name} BEFORE {event} ON objectcache"
                " WHEN NEW.keyname LIKE '%:benangmerah-used-result:%'"
                " OR NEW.keyname LIKE '%:benangmerah-used-all%'"
                " BEGIN SELECT RAISE(ABORT, 'Smoke test: the purge is refused'); END"
            )
    try:
        yield
    finally:
        with contextlib.closing(sqlite3.connect(path, timeout=30)) as db, db:
            for name in triggers:
                db.execute(f"DROP TRIGGER IF EXISTS {name}")


def logged_since(work: Path, size: int) -> str:
    """What the extension logged after its log reached this size, in bytes."""
    path = work / EXTENSION_LOG
    if not path.exists():
        return ""
    with path.open("rb") as log:
        log.seek(size)
        return log.read().decode("utf-8", errors="replace")


def log_size(work: Path) -> int:
    path = work / EXTENSION_LOG
    return path.stat().st_size if path.exists() else 0


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def texts(record: dict, field: str) -> dict[str, str]:
    return {lang: text.strip() for lang, text in record.get(field, {}).items() if text.strip()}


def moment(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def check_export(mw: Path, root: Path, work: Path) -> None:
    output = work / "export.jsonl"
    result = run_maintenance(
        mw, "BenangMerah:exportResponses", "--wikithon", SYNTHETIC, "--output", str(output)
    )
    report = result.stderr
    check(
        "Exported responses: 72" in report, "exportResponses.php exports the 72 synthetic responses"
    )
    check(
        "Consent mode: opt-in." in report and "Left out: 1 (opted out: 1, " in report,
        "exportResponses.php leaves out the response that says no, and counts it",
    )
    check(OPTED_OUT_PAGE not in report, "without --verbose, the opted-out title is not printed")
    check(output.stat().st_mode & 0o077 == 0, "the export file is readable by its owner only")

    verbose = run_maintenance(
        mw, "BenangMerah:exportResponses", "--wikithon", SYNTHETIC, "--verbose"
    )
    check(
        f"opted out: {OPTED_OUT_PAGE}" in verbose.stderr,
        "with --verbose, the opted-out title is listed, with the reason",
    )
    check(
        verbose.stdout == output.read_text(encoding="utf-8"),
        "standard output carries the same records",
    )

    records = read_jsonl(output)
    schema = json.loads((root / "schema/responses.schema.json").read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    problems = [f"{r.get('id')}: {e.message}" for r in records for e in validator.iter_errors(r)]
    check(
        not problems,
        f"all {len(records)} records fit responses.schema.json",
        "; ".join(problems[:3]),
    )
    ids = [r["id"] for r in records]
    check(ids == sorted(ids) and len(set(ids)) == len(ids), "records are sorted by id, each once")
    check(OPTED_OUT_PAGE not in ids, "the opted-out response is not in the file")
    check(all("meta" not in r for r in records), "no meta is exported by default")

    source = {r["id"]: r for r in read_jsonl(root / "data/synthetic/responses.jsonl")}
    check(
        set(ids) == set(source),
        "the file holds exactly the responses in data/synthetic/responses.jsonl",
    )
    different = [
        record["id"]
        for record in records
        if record["wikithon"] != source[record["id"]]["wikithon"]
        or texts(record, "title") != texts(source[record["id"]], "title")
        or texts(record, "text") != texts(source[record["id"]], "text")
        or moment(record["created"]) != moment(source[record["id"]]["created"])
    ]
    check(
        not different,
        "every record comes back with the same Wikithon, titles, texts and time",
        ", ".join(different[:5]),
    )
    unpinned = [
        record["id"]
        for record in records
        if not isinstance(record.get("page_id"), int)
        or not isinstance(record.get("revision_id"), int)
    ]
    check(
        not unpinned,
        "every record names the page and the revision its words were read from",
        ", ".join(unpinned[:5]),
    )
    blank = sum(1 for record in records if not record["text"])
    check(
        blank == 2,
        f"the {blank} responses without text are still exported, with an empty text object",
    )

    everything = run_maintenance(mw, "BenangMerah:exportResponses")
    check(
        "Exported responses: 75 (every Wikithon)" in everything.stderr,
        "without --wikithon, both Wikithons export",
    )


def check_consent(
    base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str], smw: bool
) -> None:
    """Benang Merah uses a proposal only with its author's own yes, or a curator's record."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    writer = Session(base)
    writer.login(credentials["WRITER_USER"], credentials["WRITER_PASS"])
    classmate = Session(base)
    classmate.login(credentials["CLASSMATE_USER"], credentials["CLASSMATE_PASS"])
    anon = Session(base)
    path = f"Special:BenangMerah/{CONSENT_WIKITHON}"
    settings = work / CONSENT_SETTINGS
    titles = (WRITER_PAGE, MOVED_PAGE, RENAMED_PAGE)

    def use_settings(values: dict[str, str] | None) -> None:
        """Other consent settings, which LocalSettings.dev.php reads; None for the defaults."""
        if values is None:
            settings.unlink(missing_ok=True)
        else:
            settings.write_text(json.dumps(values), encoding="utf-8")

    def clean_up() -> None:
        use_settings(None)
        for title in (*titles, CONSENT_RESULT_PAGE):
            admin.api(
                action="delete", title=title, reason="Smoke test: clean up", token=admin.token()
            )

    def write(session: Session, title: str, consent: str, summary: str) -> int:
        params = {
            "wikithon": CONSENT_WIKITHON,
            "title_jv": "Usulan sintetis",
            "text_jv": f"{WRITER_WORDS}.",
            "title_id": "Usulan sintetis",
            "text_id": f"{WRITER_GLOSS}.",
            "consent": consent,
            "synthetic": "yes",
        }
        text = "{{WikithonResponse\n" + "".join(f"|{k}={v}\n" for k, v in params.items()) + "}}"
        answer = session.api(
            action="edit", title=title, text=text, summary=summary, token=session.token()
        )
        if "newrevid" not in answer.get("edit", {}):
            raise SystemExit(f"FAILED: {summary}: {answer}")
        return int(answer["edit"]["pageid"])

    def view() -> str:
        status, _, html = anon.get("index.php", title=path, uselang="en")
        if status != 200:
            raise SystemExit(f"FAILED: {path} answered {status}")
        return html

    def shown(title: str, when: str) -> str:
        html = view()
        # Its words, while it says what the result's round read, which a change of
        # mind can make it say again; a link without them once it says more.
        if CHANGED in html:
            ok = WRITER_WORDS not in html
        elif smw:
            ok = WRITER_WORDS in html and WRITER_GLOSS in html
        else:
            ok = ELSEWHERE in html and WRITER_WORDS not in html
        check(
            ok and names(html, title) and WITHDRAWN not in html,
            f"{when}, Special:BenangMerah "
            + ("quotes or links to the proposal" if smw else "links to the proposal"),
        )
        return html

    def withdrawn(when: str) -> str:
        html = view()
        check(
            WITHDRAWN in html
            and WRITER_WORDS not in html
            and WRITER_GLOSS not in html
            and not any(names(html, title) for title in titles),
            f"{when}, Special:BenangMerah says the proposal was withdrawn, "
            "without its words or its name",
        )
        return html

    def export(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [
                "php",
                "maintenance/run.php",
                "BenangMerah:exportResponses",
                "--wikithon",
                CONSENT_WIKITHON,
                *args,
            ],
            cwd=mw,
            capture_output=True,
            text=True,
            check=False,
        )

    def records(session: Session) -> list[dict]:
        """The log entries about the proposal that a user may see, newest first, by page id."""
        answer = session.api(
            action="query",
            list="logevents",
            letype="benangmerah",
            leprop="ids|title|type|comment",
            lelimit="50",
        )
        return [entry for entry in answer["query"]["logevents"] if entry["logpage"] == page_id]

    def record(title: str, kind: str, reason: str) -> None:
        """A curator records consent or its withdrawal through Special:BenangMerahConsent."""
        status, _, html = curator.get("index.php", title=f"Special:BenangMerahConsent/{title}")
        form = next((f for f in forms_of(html) if "wpReason" in f["fields"]), None)
        filled = form["fields"].get("wpPage", "") if form else None
        content = html[max(html.find('id="firstHeading"'), html.find("<body"), 0) :]
        check(
            status == 200
            and filled is not None
            and filled.replace("_", " ") == title.replace("_", " "),
            "a curator gets the form on Special:BenangMerahConsent, with the page filled in",
            f"HTTP {status}, page field {filled!r}: "
            + " ".join(re.sub(r"<[^>]+>", " ", content).split())[:800],
        )
        assert form is not None
        _, _, html = submit(curator, base, form, wpRecord=kind, wpReason=reason)
        check("ext-benangmerah-consent-saved" in html, f"the curator records {kind}, with a reason")

    def moved(source: str, target: str, redirect: bool) -> None:
        params = {"action": "move", "from": source, "to": target, "token": admin.token()}
        params["reason"] = "Smoke test: move a proposal"
        if not redirect:
            params["noredirect"] = "1"
        answer = admin.api(**params)
        if "move" not in answer:
            raise SystemExit(f"FAILED: could not move {source}: {answer}")
        if smw:
            run_maintenance(mw, "SemanticMediaWiki:rebuildData", f"--page={target}")
        run_maintenance(mw, "runJobs")

    page_id = 0
    clean_up()
    try:
        # Writer writes a proposal and says yes; a result quotes it.
        page_id = write(writer, WRITER_PAGE, "yes", "Smoke test: write a proposal and say yes")
        run_maintenance(mw, "runJobs")
        example = (root / "docs/examples/clusters.json").read_text(encoding="utf-8")
        result = json.loads(example.replace(QUOTED_RESPONSE, WRITER_PAGE))
        result["wikithon"]["id"] = CONSENT_WIKITHON
        result["generated_at"] = made_now()
        result_file = work / "consent.clusters.json"
        result_file.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        run_maintenance(mw, "BenangMerah:importClusters", str(result_file))
        result_file.unlink()
        run_maintenance(mw, "runJobs")
        html = shown(WRITER_PAGE, "once its author says yes")
        check(CONSENT_NOTE in html, "the note on the result says that consent is needed")

        # No job runs between an edit and the view that follows it: a change of
        # mind counts at once.
        write(writer, WRITER_PAGE, "", "Smoke test: take the yes back")
        withdrawn("as soon as its author takes the yes back")
        write(classmate, WRITER_PAGE, "yes", "Smoke test: say yes on someone else's page")
        withdrawn("when another user says yes on the author's page")
        if smw:
            answer = export("--verbose")
            check(
                answer.returncode == 0
                and "Exported responses: 0 (" in answer.stderr
                and "Consent mode: opt-in." in answer.stderr
                and "Left out: 1 (" in answer.stderr
                and f"consent not given by the author: {WRITER_PAGE}" in answer.stderr,
                "exportResponses.php leaves it out too, as consent not given by the author",
                answer.stderr.strip()[-300:],
            )

        # An adult-only Wikithon may run in opt-out mode instead.
        use_settings({"BenangMerahConsentMode": "opt-out"})
        html = shown(WRITER_PAGE, "in opt-out mode, without its author's yes")
        check(OPT_OUT_NOTE in html, "in opt-out mode, the note says which proposals are left out")
        if smw:
            answer = export()
            check(
                "Exported responses: 1 (" in answer.stderr
                and "Consent mode: opt-out." in answer.stderr,
                "in opt-out mode, exportResponses.php exports it",
                answer.stderr.strip()[-300:],
            )
        write(writer, WRITER_PAGE, "no", "Smoke test: say no")
        withdrawn("in opt-out mode, once its author says no")
        use_settings(None)
        write(writer, WRITER_PAGE, "yes", "Smoke test: say yes again")
        shown(WRITER_PAGE, "back in opt-in mode, once its author says yes again")

        # A no ends the yes it stands next to: when someone else takes that no off
        # again, the yes still on the page is no longer the author's own.
        answer = writer.api(
            action="edit",
            title=WRITER_PAGE,
            appendtext="\n[[Category:Benang Merah opt-out]]",
            summary="Smoke test: say no, and leave the yes on the page",
            token=writer.token(),
        )
        if answer.get("edit", {}).get("result") != "Success":
            raise SystemExit(f"FAILED: could not say no next to the yes: {answer}")
        withdrawn("once its author adds the opt-out category and leaves the yes")
        write(classmate, WRITER_PAGE, "yes", "Smoke test: take someone else's no off")
        withdrawn("and still, when another user takes that category off again")
        if smw:
            answer = export("--verbose")
            check(
                "Exported responses: 0 (" in answer.stderr
                and f"consent not given by the author: {WRITER_PAGE}" in answer.stderr,
                "exportResponses.php leaves it out too, as consent not given by the author",
                answer.stderr.strip()[-300:],
            )
        write(writer, WRITER_PAGE, "no", "Smoke test: say no once more")
        write(writer, WRITER_PAGE, "yes", "Smoke test: say yes once more")
        shown(WRITER_PAGE, "until its author says yes again themself")

        # Only a curator with the consent right records consent given outside the wiki.
        write(classmate, WRITER_PAGE, "", "Smoke test: take someone else's yes away")
        withdrawn("once another user takes the author's yes away")
        form_page = f"Special:BenangMerahConsent/{WRITER_PAGE}"
        _, _, html = classmate.get("index.php", title=form_page)
        offered = any("wpReason" in f["fields"] for f in forms_of(html))
        classmate.post(
            "index.php",
            {
                "title": "Special:BenangMerahConsent",
                "wpPage": WRITER_PAGE,
                "wpRecord": "consent",
                "wpReason": "Smoke test: a classmate says the writer agreed on paper",
                "wpEditToken": classmate.token(),
            },
        )
        check(
            not offered and not records(curator),
            "a user without the consent right gets no consent form, and a post records nothing",
        )
        # The writer's own yes, given outside the wiki; a guardian's agreement is
        # another record (see check_guardian).
        reason = "Smoke test: the writer agreed on a paper form, which the school keeps"
        record(WRITER_PAGE, "consent", reason)
        shown(WRITER_PAGE, "once a curator records consent given outside the wiki")
        entries = records(curator)
        check(
            len(entries) == 1
            and entries[0]["action"] == "consent"
            and entries[0].get("comment") == reason,
            "the record is in the Benang Merah log, with its reason",
            json.dumps(entries)[:300],
        )
        check(not records(anon), "readers without the consent right do not see the log")

        # A moved proposal is followed, with or without a redirect.
        moved(WRITER_PAGE, MOVED_PAGE, redirect=True)
        shown(MOVED_PAGE, "once the proposal is moved, leaving a redirect")
        moved(MOVED_PAGE, RENAMED_PAGE, redirect=False)
        shown(RENAMED_PAGE, "once it is moved again, without a redirect")

        # The author's no wins over any record; a recorded withdrawal over any yes.
        write(writer, RENAMED_PAGE, "no", "Smoke test: say no")
        withdrawn("once its author says no, whatever a curator recorded")
        write(classmate, RENAMED_PAGE, "", "Smoke test: take someone else's no off")
        withdrawn("and still once another user takes that no off, whatever a curator recorded")
        write(writer, RENAMED_PAGE, "yes", "Smoke test: say yes again")
        shown(RENAMED_PAGE, "once its author says yes again")

        # A consent setting that cannot be used stops the export and keeps every
        # proposal out of the views, saying why; a namespace prefix is fine.
        for values, problem in (
            ({"BenangMerahConsentMode": "opt-maybe"}, "which is not a consent mode"),
            (
                {"BenangMerahConsentCategory": "Smoke test category without a page"},
                "which has no page on this wiki",
            ),
            (
                {"BenangMerahOptOutCategory": "Help:Benang Merah opt-out"},
                "which is not the name of a category",
            ),
        ):
            [(name, value)] = values.items()
            setting = f"$wg{name}"
            use_settings(values)
            html = withdrawn(f"while {setting} is {value}")
            check(
                SETTINGS_ERROR in html and setting in html and problem in html,
                f"Special:BenangMerah says that {setting} is not usable",
            )
            if smw:
                output = work / "consent-export.jsonl"
                answer = export("--output", str(output))
                check(
                    answer.returncode != 0
                    and not answer.stdout.strip()
                    and not output.exists()
                    and "The export stopped before reading any proposal" in answer.stderr
                    and setting in answer.stderr
                    and problem in answer.stderr,
                    f"exportResponses.php stops, writes nothing and says {setting} is not usable",
                    answer.stderr.strip()[-300:],
                )
        use_settings({"BenangMerahConsentCategory": "Category:Benang Merah consent"})
        html = shown(RENAMED_PAGE, "with the consent category named with its namespace")
        check(SETTINGS_ERROR not in html, "a namespace prefix in the setting is not an error")
        use_settings(None)

        record(RENAMED_PAGE, "withdraw", "Smoke test: the author asked to withdraw it")
        withdrawn("once a curator records that consent was withdrawn, though the author says yes")
        entries = records(curator)
        check(
            [entry["action"] for entry in entries] == ["withdraw", "consent"],
            "both records are in the log, under the page however it moved",
        )
    finally:
        # A failure above is the one to report.
        with contextlib.suppress(SystemExit):
            clean_up()


def check_answers(
    base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str], smw: bool
) -> None:
    """Consent comes from what each revision answered when it was saved, never from
    the templates as they are now, and only a named account is an author."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    writer = Session(base)
    writer.login(credentials["WRITER_USER"], credentials["WRITER_PASS"])
    classmate = Session(base)
    classmate.login(credentials["CLASSMATE_USER"], credentials["CLASSMATE_PASS"])
    visitor = Session(base)
    anon = Session(base)
    path = f"Special:BenangMerah/{ANSWERS_WIKITHON}"
    # The template as the seed has it, even after a run that stopped halfway.
    template = page_text(admin, TEMPLATE).replace(CONSENT_DEFAULT, CONSENT_SWITCH)

    def view() -> str:
        status, _, html = anon.get("index.php", title=path, uselang="en")
        if status != 200:
            raise SystemExit(f"FAILED: {path} answered {status}")
        return html

    def withdrawn(html: str) -> bool:
        return WITHDRAWN in html and ANSWERED_WORDS not in html and not names(html, ANSWERED_PAGE)

    def save(session: Session, title: str, text: str, summary: str) -> dict:
        answer = session.api(
            action="edit", title=title, text=text, summary=summary, token=session.token()
        )
        if "newrevid" not in answer.get("edit", {}):
            raise SystemExit(f"FAILED: {summary}: {answer}")
        return answer["edit"]

    def write(session: Session, consent: str, summary: str) -> None:
        write_proposal(session, ANSWERED_PAGE, ANSWERS_WIKITHON, ANSWERED_WORDS, summary, consent)

    def exported(when: str, *expected: str) -> None:
        if not smw:
            return
        answer = export_wikithon(mw, ANSWERS_WIKITHON, "--verbose")
        check(
            answer.returncode == 0 and all(line in answer.stderr for line in expected),
            f"{when}, exportResponses.php agrees",
            answer.stderr.strip()[-600:],
        )

    def use_template(text: str, summary: str) -> None:
        # Reading it back also waits for the save's own updates, which queue the jobs
        # that render the pages using it again.
        if page_text(admin, TEMPLATE) != text:
            save(admin, TEMPLATE, text, summary)
            check(page_text(admin, TEMPLATE) == text, f"{summary}: the template is saved")
        run_maintenance(mw, "runJobs")

    def clean_up() -> None:
        other_settings(work, None)
        use_template(template, "Smoke test: put the consent switch back")
        delete_pages(admin, ANSWERED_PAGE, TEMPORARY_PAGE, SUBOBJECT_PAGE, ANSWERS_RESULT_PAGE)

    clean_up()
    try:
        # Writer saves a proposal without a yes. A logged-out visitor writes one with a
        # temporary account and says yes. A result quotes the first and names the second.
        write(writer, "", "Smoke test: write a proposal without a yes")
        other_settings(work, {"TemporaryAccounts": True})
        params = {"wikithon": ANSWERS_WIKITHON, "title_id": "Usulan sintetis", "consent": "yes"}
        params |= {"text_id": "Usulan sintetis dari akun sementara.", "synthetic": "yes"}
        text = "{{WikithonResponse\n" + "".join(f"|{k}={v}\n" for k, v in params.items()) + "}}"
        saved = save(visitor, TEMPORARY_PAGE, text, "Smoke test: write with a temporary account")
        author = first_author(anon, TEMPORARY_PAGE)
        check(
            author.startswith("~"),
            "a logged-out visitor writes a proposal with a temporary account and says yes",
            f"{author!r}: {saved}",
        )
        proposals = {QUOTED_RESPONSE: ANSWERED_PAGE, KONSELOR: TEMPORARY_PAGE}
        import_result(mw, root, work, ANSWERS_WIKITHON, proposals)
        html = view()
        check(withdrawn(html), "a proposal saved without a yes is withdrawn")
        check(
            not names(html, TEMPORARY_PAGE),
            "a yes saved with a temporary account is not its author's, as with an IP address",
        )
        exported(
            "for both",
            f"no consent: {ANSWERED_PAGE}",
            f"consent not given by the author: {TEMPORARY_PAGE}",
        )
        other_settings(work, {"TemporaryAccounts": True, "BenangMerahConsentMode": "opt-out"})
        check(
            names(view(), TEMPORARY_PAGE),
            "in opt-out mode, the proposal written with a temporary account is used",
        )
        other_settings(work, {"TemporaryAccounts": True})

        # The template gets a default for its consent switch: every page that has no
        # answer now renders in the consent category, as its category links show.
        tidied = template.replace(CONSENT_SWITCH, CONSENT_DEFAULT, 1)
        check(tidied != template, "the response template has the consent switch this check changes")
        use_template(tidied, "Smoke test: give the consent switch a default")
        check(
            "Category:Benang Merah consent" in categories_of(anon, ANSWERED_PAGE),
            "after the template change, the proposal's category links name the consent category",
        )
        check(
            withdrawn(view()),
            "a template change does not turn the revision saved without a yes into a yes",
        )
        exported("after the template change", f"no consent: {ANSWERED_PAGE}")
        write(classmate, "yes", "Smoke test: say yes on someone else's page")
        check(
            withdrawn(view()),
            "nor does it make the author's first revision the one that said yes, "
            "once another account adds a yes",
        )
        exported(
            "once another account adds a yes",
            f"consent not given by the author: {ANSWERED_PAGE}",
        )
        use_template(template, "Smoke test: put the consent switch back")

        # The author's own yes, as it is saved, counts.
        write(writer, "", "Smoke test: take the yes back")
        write(writer, "yes", "Smoke test: say yes")
        check(names(view(), ANSWERED_PAGE), "once its author saves a yes, the proposal is used")

        if smw:
            # One page per proposal: a proposal kept as a subobject shares its page's
            # consent, author and review, so the export leaves it out.
            subobject = (
                f"{{{{#subobject:another_proposal|Response wikithon={ANSWERS_WIKITHON}"
                "|Response text id=Usulan sintetis kedua di halaman yang sama.}}"
            )
            write_proposal(
                writer,
                SUBOBJECT_PAGE,
                ANSWERS_WIKITHON,
                "Usulan sintetis pertama",
                "Smoke test: write a page that holds a proposal",
            )
            text = page_text(admin, SUBOBJECT_PAGE) + "\n" + subobject
            save(writer, SUBOBJECT_PAGE, text, "Smoke test: keep a second proposal as a subobject")
            check(
                page_text(admin, SUBOBJECT_PAGE).endswith(subobject),
                "a page keeps a second proposal as a subobject",
            )
            answer = export_wikithon(mw, ANSWERS_WIKITHON, "--verbose")
            ids = [record["id"] for record in records_of(answer)]
            check(
                answer.returncode == 0
                and SUBOBJECT_PAGE in ids
                and not any("#" in record_id for record_id in ids)
                and f"a subobject, not a page of its own: {SUBOBJECT_PAGE}#another_proposal"
                in answer.stderr,
                "exportResponses.php leaves out a proposal kept as a subobject, and says so",
                answer.stderr.strip()[-600:],
            )
    finally:
        # A failure above is the one to report.
        with contextlib.suppress(SystemExit):
            clean_up()


def check_guardian(
    base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str], smw: bool
) -> None:
    """A proposal whose page gave an age band under 18, or none, waits for a
    curator's record that a parent or guardian agreed, or that its writer is 18
    or over, then is used. Only the band the writer saved counts, one way. The
    result names the page and revision of each proposal, so the views keep which
    are used, and each record changes their counts at once. With Semantic
    MediaWiki, Special:BenangMerahConsent lists the proposals of the Wikithon
    that wait, puts the ones ticked in its form, and lists them no more once
    recorded; without it, it says that the list needs it."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    writer = Session(base)
    writer.login(credentials["WRITER_USER"], credentials["WRITER_PASS"])
    classmate = Session(base)
    classmate.login(credentials["CLASSMATE_USER"], credentials["CLASSMATE_PASS"])
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    anon = Session(base)
    path = f"Special:BenangMerah/{GUARDIAN_WIKITHON}"
    under18 = {"BenangMerahGuardianRecord": "under18"}
    # A wiki that keeps age bands off its pages, as one open to school pupils should.
    no_bands = under18 | {"BenangMerahAgeBandProperty": None}

    def view() -> str:
        status, _, html = anon.get("index.php", title=path, uselang="en")
        if status != 200:
            raise SystemExit(f"FAILED: {path} answered {status}")
        return html

    def counted(html: str) -> list[str | None]:
        """What the result view and the result page count."""
        _, _, page = anon.get("index.php", title=GUARDIAN_RESULT_PAGE, uselang="en")
        return [total(html), total(page)]

    def young_out(html: str) -> bool:
        return WITHDRAWN in html and YOUNG_WORDS not in html and not names(html, YOUNG_PAGE)

    def write(title: str, words: str, age_band: str, session: Session | None = None) -> None:
        summary = f"Smoke test: a proposal that gives the age band {age_band}"
        write_proposal(
            session or writer, title, GUARDIAN_WIKITHON, words, summary, age_band=age_band
        )

    def send(kind: str, titles: list[str], reason: str) -> str:
        """What a curator gets once they record it on Special:BenangMerahConsent,
        for one page or several at once."""
        _, _, html = curator.get("index.php", title="Special:BenangMerahConsent", uselang="en")
        form = next((f for f in forms_of(html) if "wpReason" in f["fields"]), None)
        check(form is not None, "a curator gets the form on Special:BenangMerahConsent")
        assert form is not None
        values = {"wpPage": "", "wpPages": "\n".join(titles), "wpRecord": kind, "wpReason": reason}
        return submit(curator, base, form, **values)[2]

    def record(kind: str, titles: list[str], reason: str) -> None:
        html = send(kind, titles, reason)
        check(
            "ext-benangmerah-consent-saved" in html and all(names(html, t) for t in titles),
            f"the curator records {kind}, with a reason, for "
            + ("several pages at once" if len(titles) > 1 else "one page"),
        )

    def text_of(html: str) -> str:
        return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())

    def consent_page(**params: str) -> str:
        """Special:BenangMerahConsent as the curator sees it, with the Wikithon of
        this check chosen in the list of proposals that wait."""
        query = {"bm-wikithon": GUARDIAN_WIKITHON, **params}
        status, _, html = curator.get(
            "index.php", title="Special:BenangMerahConsent", uselang="en", **query
        )
        if status != 200:
            raise SystemExit(f"FAILED: Special:BenangMerahConsent answered {status}")
        return html

    def waiting_part(html: str) -> str:
        """The list of proposals that wait, under the form."""
        return html.split(WAITING_SECTION, 1)[1] if WAITING_SECTION in html else ""

    def waiting(html: str) -> set[str]:
        """Which of this check's proposals the list names."""
        return {title for title in (YOUNG_PAGE, ADULT_PAGE) if names(waiting_part(html), title)}

    def in_form(html: str) -> list[str]:
        """The pages in the form's field for several pages, one per line."""
        found = re.search(r'<textarea[^>]*name="wpPages"[^>]*>(.*?)</textarea>', html, re.S)
        return unescape(found.group(1)).split("\n") if found and found.group(1) else []

    def record_from_list(kind: str, title: str, reason: str) -> None:
        """Tick a proposal in the list, put it in the form, and record it there."""
        page_id = str(page_info(admin, title)[0]["pageid"])
        html = consent_page(**{"bm-fill": "ticked", "bm-pick[]": page_id})
        check(
            in_form(html) == [title.replace("_", " ")]
            and "One proposal is now in the field for several proposal pages" in html,
            "a proposal ticked in the list is put in the form, which says so",
            json.dumps(in_form(html)),
        )
        form = next((f for f in forms_of(html) if "wpReason" in f["fields"]), None)
        check(
            form is not None and form["fields"].get("bm-wikithon") == GUARDIAN_WIKITHON,
            "the form keeps the Wikithon of the list",
        )
        assert form is not None
        html = submit(
            curator,
            base,
            form,
            wpPages="\n".join(in_form(html)),
            wpRecord=kind,
            wpReason=reason,
        )[2]
        check(
            "ext-benangmerah-consent-saved" in html and names(html, title),
            f"the curator records {kind} for it from the form",
        )
        check(
            title not in waiting(html) and WAITING_SECTION in html,
            "once recorded, the list of that Wikithon, shown again, no longer names it",
        )

    def logged(kind: str, reason: str) -> set[str]:
        """The pages that the curator's entries of this kind, with this reason, are for."""
        entries = curator.api(
            action="query",
            list="logevents",
            letype="benangmerah",
            leaction=f"benangmerah/{kind}",
            leprop="title|user|comment",
            lelimit="50",
        )["query"]["logevents"]
        return {
            entry["title"].replace(" ", "_")
            for entry in entries
            if entry.get("user") == credentials["CURATOR_USER"] and entry.get("comment") == reason
        }

    def exported(when: str, *expected: str) -> list[str]:
        if not smw:
            return []
        answer = export_wikithon(mw, GUARDIAN_WIKITHON, "--verbose")
        check(
            answer.returncode == 0 and all(line in answer.stderr for line in expected),
            f"{when}, exportResponses.php agrees",
            answer.stderr.strip()[-600:],
        )
        return [record["id"] for record in records_of(answer)]

    def clean_up() -> None:
        other_settings(work, None)
        delete_pages(admin, YOUNG_PAGE, ADULT_PAGE, GUARDIAN_RESULT_PAGE)

    clean_up()
    try:
        write(YOUNG_PAGE, YOUNG_WORDS, "16-17")
        write(ADULT_PAGE, "Usulan sintetis dari penulis yang sudah dewasa", "18-19")
        import_result(
            mw,
            root,
            work,
            GUARDIAN_WIKITHON,
            {QUOTED_RESPONSE: YOUNG_PAGE, KONSELOR: ADULT_PAGE},
            pinned_to(admin, YOUNG_PAGE, ADULT_PAGE, EXAMPLE_PROPOSALS[0]),
        )
        html = view()
        check(
            names(html, YOUNG_PAGE) and GUARDIAN_NOTE not in html,
            "with no guardian's record asked for, as in the development wiki, a yes is enough",
        )
        html = consent_page()
        check(
            NOT_ASKED in text_of(html) and not waiting(html),
            "and Special:BenangMerahConsent says that no proposal waits for one",
        )
        check(
            bool(kept_decisions(work, page_info(admin, GUARDIAN_RESULT_PAGE)[0]["pageid"])),
            "the views keep which of its proposals are used",
        )

        other_settings(work, under18)
        html = view()
        check(GUARDIAN_NOTE in html, "the note under the result says who needs a guardian's record")
        check(young_out(html), "a proposal whose writer is under 18 waits for a guardian's record")
        if smw:
            check(names(html, ADULT_PAGE), "a proposal whose writer is 18 or over needs none")
        else:
            check(
                not names(html, ADULT_PAGE),
                "without Semantic MediaWiki no age band can be read, so that proposal waits too",
            )
        exported("while it waits", f"{NO_GUARDIAN}: {YOUNG_PAGE}", "Guardian's record: needed")
        html = consent_page()
        if smw:
            check(
                GUARDIAN_WIKITHON
                in next((f["menus"]["bm-wikithon"] for f in forms_of(html) if f["menus"]), []),
                "Special:BenangMerahConsent offers the Wikithon in its list of proposals that wait",
            )
            check(
                waiting(html) == {YOUNG_PAGE},
                "and lists the proposal whose writer is under 18, not the one 18 or over",
                json.dumps(sorted(waiting(html))),
            )
        else:
            check(
                NEEDS_SMW in text_of(html) and not waiting(html),
                "Special:BenangMerahConsent says that its list of proposals that wait needs"
                " Semantic MediaWiki",
            )

        # Only the age band the writer saved counts, and only one way: once the page
        # gave a band under 18, no later band spares it the record.
        write(YOUNG_PAGE, YOUNG_WORDS, "18 or over", classmate)
        check(
            young_out(view()),
            "an age band of 18 or over that another account saves on the page spares nothing",
        )
        # Another value, since saving the same text again makes no revision.
        write(YOUNG_PAGE, YOUNG_WORDS, "18+")
        check(
            young_out(view()),
            "nor does one the writer saves later, once the page gave a band under 18",
        )
        exported("once the age band changed", f"{NO_GUARDIAN}: {YOUNG_PAGE}")

        # With no age band on the wiki, every proposal waits for a curator's record,
        # which may say that the writer is 18 or over, from the host's own registration.
        other_settings(work, no_bands)
        html = view()
        check(
            young_out(html) and not names(html, ADULT_PAGE),
            "with no age band read, the proposal whose writer gave 18 or over waits too",
        )
        reason = "Smoke test: the host's registration shows the writer is 18 or over"
        if smw:
            html = consent_page()
            check(
                waiting(html) == {YOUNG_PAGE, ADULT_PAGE},
                "the list of proposals that wait names both",
                json.dumps(sorted(waiting(html))),
            )
            html = consent_page(**{"bm-fill": "all"})
            check(
                in_form(html) == sorted(t.replace("_", " ") for t in (ADULT_PAGE, YOUNG_PAGE)),
                "all of them can be put in the form at once",
                json.dumps(in_form(html)),
            )
            html = consent_page(**{"bm-fill": "ticked"})
            check(
                not in_form(html) and "No proposal was put in the form" in html,
                "with none ticked, none is put in the form, and the page says so",
            )
            record_from_list("adult", ADULT_PAGE, reason)
        else:
            record("adult", [ADULT_PAGE], reason)
        html = view()
        check(
            names(html, ADULT_PAGE) and young_out(html),
            "a record that the writer is 18 or over lets that proposal be used, and only that one",
        )
        check(
            ADULT_PAGE in logged("adult", reason),
            "the record is in the consent log, with who recorded it",
        )
        if smw:
            ids = exported("once 18 or over is recorded")
            check(
                ADULT_PAGE in ids and YOUNG_PAGE not in ids,
                "exportResponses.php exports that proposal only",
            )

        # A page the curator may not read is skipped in the words a title without a
        # page gets, so that the form never tells whether a page exists.
        other_settings(work, no_bands | {"BenangMerahDevLocked": [YOUNG_PAGE]})
        reason = "Smoke test: a page the curator may not read"
        for title, what in (
            (YOUNG_PAGE, "a page the curator may not read"),
            (NO_SUCH_PAGE, "a title without a page"),
        ):
            text = text_of(send("guardian", [title], reason))
            check(
                "Nothing was recorded: " + NOT_READABLE.format(title) in text,
                f"{what} is not recorded, in the same words",
                text[-600:],
            )
        html = send("guardian", [ADULT_PAGE, YOUNG_PAGE], reason)
        check(
            "ext-benangmerah-consent-saved" in html
            and "Not recorded: " + NOT_READABLE.format(YOUNG_PAGE) in text_of(html)
            and logged("guardian", reason) == {ADULT_PAGE},
            "named with a page the curator may read, it is skipped and the other is recorded",
        )
        if smw:
            html = consent_page()
            check(
                not waiting(html)
                and NONE_WAITING.format(GUARDIAN_WIKITHON.replace("_", " ")) in text_of(html),
                "nor does the list of proposals that wait name a page the curator may not read",
            )
            other_settings(work, no_bands | {"BenangMerahDevLocked": [GUARDIAN_WIKITHON]})
            html = consent_page()
            offered = [w for f in forms_of(html) for w in f["menus"].get("bm-wikithon", [])]
            check(
                bool(offered) and GUARDIAN_WIKITHON not in offered and not waiting(html),
                "nor offer a Wikithon whose page the curator may not read, or list its proposals",
                ", ".join(offered),
            )
        other_settings(work, no_bands)
        kept = cache_control(curator, "Special:BenangMerahConsent")
        check(
            "no-store" in kept,
            "Special:BenangMerahConsent tells browsers and caches not to keep it",
            kept,
        )

        check(
            counted(view()) == ["1", "1"],
            "before it, the result view and the result page count the one proposal used",
            json.dumps(counted(view())),
        )
        reason = "Smoke test: the guardians agreed on paper, which the school keeps"
        record("guardian", [YOUNG_PAGE, ADULT_PAGE], reason)
        html = view()
        check(
            names(html, YOUNG_PAGE) and names(html, ADULT_PAGE) and not young_out(html),
            "once the agreement is recorded, both proposals are used",
        )
        check(
            counted(html) == ["2", "2"],
            "and at once the result view and the result page count both",
            json.dumps(counted(html)),
        )
        check(
            {YOUNG_PAGE, ADULT_PAGE} <= logged("guardian", reason),
            "each page gets an entry of its own in the consent log, with who recorded it",
        )
        if smw:
            ids = exported("once it is recorded")
            check(YOUNG_PAGE in ids and ADULT_PAGE in ids, "exportResponses.php exports both")

        if smw:
            check(
                not waiting(consent_page()),
                "and no longer waits for a record in the list on Special:BenangMerahConsent",
            )
        record("guardian-withdraw", [YOUNG_PAGE], "Smoke test: a guardian withdrew")
        html = view()
        check(young_out(html), "a recorded withdrawal takes the proposal out again")
        check(
            counted(html) == ["1", "1"],
            "and at once out of the counts of the result view and the result page",
            json.dumps(counted(html)),
        )
        exported("once it is withdrawn", f"{GUARDIAN_WITHDRAWN}: {YOUNG_PAGE}")
        if smw:
            html = consent_page()
            check(
                waiting(html) == {YOUNG_PAGE} and RECORD_WITHDRAWN in text_of(waiting_part(html)),
                "and back into the list of proposals that wait, which says it was withdrawn",
                text_of(waiting_part(html))[:600],
            )
            check(
                not in_form(consent_page(**{"bm-fill": "all"})),
                "where only a tick puts it in the form again, not the button for all of them",
            )
            page_id = str(page_info(admin, YOUNG_PAGE)[0]["pageid"])
            html = consent_page(**{"bm-fill": "ticked", "bm-pick[]": page_id})
            check(
                in_form(html) == [YOUNG_PAGE.replace("_", " ")],
                "and a tick does",
                json.dumps(in_form(html)),
            )

        # A withdrawal is a no, and a no always wins: it counts also for a proposal
        # that would need no such record, until a curator records one again.
        record("guardian-withdraw", [ADULT_PAGE], "Smoke test: the writer is not 18 after all")
        for values, when in (
            (under18, "whose page gives an age band of 18 or over"),
            (None, "on a wiki that asks for no such record"),
        ):
            other_settings(work, values)
            html = view()
            check(
                young_out(html) and not names(html, ADULT_PAGE),
                f"a recorded withdrawal also takes out a proposal {when}",
            )
            check(
                not exported(
                    "for a proposal " + when,
                    f"{GUARDIAN_WITHDRAWN}: {YOUNG_PAGE}",
                    f"{GUARDIAN_WITHDRAWN}: {ADULT_PAGE}",
                ),
                "and out of the export",
            )
        reason = "Smoke test: the registration was right, the writer is 18 or over"
        record("adult", [ADULT_PAGE], reason)
        html = view()
        check(
            names(html, ADULT_PAGE) and young_out(html),
            "and until a curator records one again, for that proposal only",
        )
        other_settings(work, no_bands)
        check(
            names(view(), ADULT_PAGE),
            "which counts on a wiki that asks for the record as well",
        )

        other_settings(work, {"BenangMerahGuardianRecord": "sometimes"})
        html = view()
        check(
            SETTINGS_ERROR in html
            and "$wgBenangMerahGuardianRecord" in html
            and not names(html, ADULT_PAGE),
            "a value the setting does not know keeps every proposal out, and the view says why",
        )
        html = consent_page()
        check(
            "No proposal is listed here until an administrator fixes these settings"
            in text_of(html)
            and "$wgBenangMerahGuardianRecord" in waiting_part(html)
            and not waiting(html),
            "and Special:BenangMerahConsent lists no proposal that waits, and says why",
        )
    finally:
        # A failure above is the one to report.
        with contextlib.suppress(SystemExit):
            clean_up()


def check_consent_limit(base: str, mw: Path, work: Path, credentials: dict[str, str]) -> None:
    """Each page that a curator records on Special:BenangMerahConsent counts
    towards $wgRateLimits['benangmerah-consent']: a record that would go past
    the limit is refused, with MediaWiki's message for a rate limit, and none
    of its pages is recorded."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    writer = Session(base)
    writer.login(credentials["WRITER_USER"], credentials["WRITER_PASS"])
    # A curator of this check's own, new at each run: the limit counts every page
    # an account recorded in the last hour, in other checks or an earlier run too.
    # Its name, which every page shows, is unlike the proposals' titles.
    name = f"Limited curator {int(time.time())}"
    password = secrets.token_hex(12)
    run_maintenance(
        mw, "createAndPromote", "--custom-groups", "benangmerah-curator", name, password
    )
    curator = Session(base)
    curator.login(name, password)
    [message] = curator.api(
        action="query", meta="allmessages", ammessages="actionthrottledtext", amlang="en"
    )["query"]["allmessages"]
    throttled = " ".join(message["content"].split())
    reason = "Smoke test: the writers agreed on paper, which the school keeps"

    def text_of(html: str) -> str:
        return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())

    def send(titles: list[str]) -> str:
        """What the curator gets once they record consent for these pages at once."""
        _, _, html = curator.get("index.php", title="Special:BenangMerahConsent", uselang="en")
        form = next((f for f in forms_of(html) if "wpReason" in f["fields"]), None)
        if form is None:
            raise SystemExit("FAILED: the curator gets no form on Special:BenangMerahConsent")
        values = {"wpPages": "\n".join(titles), "wpRecord": "consent", "wpReason": reason}
        return submit(curator, base, form, wpPage="", **values)[2]

    def saved(html: str, titles: list[str]) -> bool:
        return "ext-benangmerah-consent-saved" in html and all(names(html, t) for t in titles)

    def logged() -> list[str]:
        """The pages of the curator's entries in the consent log, sorted."""
        entries = curator.api(
            action="query",
            list="logevents",
            letype="benangmerah",
            leuser=name,
            leprop="title",
            lelimit="50",
        )["query"]["logevents"]
        return sorted(entry["title"].replace(" ", "_") for entry in entries)

    def clean_up() -> None:
        other_settings(work, None)
        delete_pages(admin, *LIMIT_PAGES)

    first, second, third, fourth = LIMIT_PAGES
    clean_up()
    try:
        for n, title in enumerate(LIMIT_PAGES, 1):
            summary = "Smoke test: a proposal for the consent page's rate limit"
            words = f"Usulan sintetis {n} untuk menguji batas halaman persetujuan"
            write_proposal(writer, title, LIMIT_WIKITHON, words, summary, consent="")

        # LocalSettings.dev.php makes it the limit of every account, only while the
        # file names it, so that no other check meets it.
        other_settings(work, {"BenangMerahDevConsentLimit": CONSENT_LIMIT})
        check(
            saved(send([first]), [first]),
            "with a limit of 3 pages an hour, a curator records consent for one page",
        )
        check(
            saved(send([second, third]), [second, third]),
            "then for two at once, which makes 3",
        )
        html = send([fourth])
        check(
            throttled in text_of(html) and "ext-benangmerah-consent-saved" not in html,
            "the next page is refused, with MediaWiki's message for a rate limit",
            text_of(content_of(html))[:600],
        )
        check(
            logged() == [first, second, third],
            "and nothing is recorded for it: the log holds the first 3 pages only",
            json.dumps(logged()),
        )

        other_settings(work, None)
        check(
            saved(send([fourth]), [fourth]) and logged() == list(LIMIT_PAGES),
            "with the extension's limit of 1,000 an hour back, the same record is saved",
            json.dumps(logged()),
        )
    finally:
        # A failure above is the one to report.
        with contextlib.suppress(SystemExit):
            clean_up()


def check_rights_apart(base: str, mw: Path, work: Path, credentials: dict[str, str]) -> None:
    """The curator right and the consent right. As set up by default, both go to
    administrators and to the Benang Merah curators, as the curator right alone
    did before the consent right existed. A wiki can give them apart, so that
    some curators group proposals without seeing anything about their writers;
    and a wiki that takes the curator right from administrators, as
    docs/before-real-data.md suggests, takes the consent right with it."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    both = {"benangmerah-curate", "benangmerah-consent"}
    view = f"Special:BenangMerah/{EXAMPLE}"
    flagged = "No text in any language"

    def rights(session: Session) -> set[str]:
        """The extension's rights that an account holds."""
        info = session.api(action="query", meta="userinfo", uiprop="rights")["query"]["userinfo"]
        return {right for right in info.get("rights", []) if right.startswith("benangmerah-")}

    def consent_page(session: Session) -> tuple[bool, str]:
        """Whether an account gets the form on Special:BenangMerahConsent, and the page's text."""
        _, _, html = session.get("index.php", title="Special:BenangMerahConsent", uselang="en")
        text = " ".join(unescape(re.sub(r"<[^>]+>", " ", content_of(html))).split())
        return any("wpReason" in form["fields"] for form in forms_of(html)), text

    def log_entries(session: Session) -> int:
        """How many entries of the consent log an account can read, through the API."""
        answer = session.api(action="query", list="logevents", letype="benangmerah", lelimit="50")
        return len(answer["query"]["logevents"])

    def refused(session: Session) -> bool:
        """Whether Special:BenangMerahConsent refuses an account, naming what it may not do."""
        form, text = consent_page(session)
        return not form and "keep Benang Merah consent records" in text

    check(
        rights(admin) == both and rights(curator) == both,
        "as set up by default, administrators and the Benang Merah curators hold both the curator"
        " right and the consent right",
        f"Admin: {sorted(rights(admin))}, Curator: {sorted(rights(curator))}",
    )
    _, _, html = curator.get("index.php", title=view, uselang="en")
    check(
        flagged in html and log_entries(curator) > 0,
        "Curator sees the flagged proposals of the example result and reads the consent log",
    )

    # Names new at each run, which every page shows, unlike the proposals' titles.
    stamp = int(time.time())
    accounts = {
        "youth-curator": f"Grouping volunteer {stamp}",
        "consent-keeper": f"Consent keeper {stamp}",
    }
    password = secrets.token_hex(12)
    groups = {
        "youth-curator": {"benangmerah-curate": True},
        "consent-keeper": {"benangmerah-consent": True},
        "sysop": {"benangmerah-curate": False},
    }
    try:
        # As a wiki would set them in LocalSettings.php, which the extension's defaults follow.
        other_settings(work, {"BenangMerahDevGroupPermissions": groups})
        sessions = {}
        for group, name in accounts.items():
            run_maintenance(mw, "createAndPromote", "--custom-groups", group, name, password)
            sessions[group] = Session(base)
            sessions[group].login(name, password)
        grouper, keeper = sessions["youth-curator"], sessions["consent-keeper"]

        check(
            rights(grouper) == {"benangmerah-curate"} and rights(keeper) == {"benangmerah-consent"},
            "a group the wiki gives the curator right only holds that one, and one it gives the"
            " consent right only holds that one",
            f"{sorted(rights(grouper))}, {sorted(rights(keeper))}",
        )
        _, _, html = grouper.get("index.php", title=view, uselang="en")
        check(
            "wpEditToken" in html
            and "ext-benangmerah-flags" not in html
            and "Contoh_judul_templat" not in html
            and flagged not in html,
            "a curator with the curator right only gets the curator controls, and no flagged"
            " proposal, reason or note",
        )
        check(
            refused(grouper) and log_entries(grouper) == 0,
            "and Special:BenangMerahConsent refuses them, saying what they may not do, and the"
            " consent log shows them nothing",
            consent_page(grouper)[1][:400],
        )
        _, _, html = keeper.get("index.php", title=view, uselang="en")
        check(
            flagged in html and "wpEditToken" not in html,
            "an account with the consent right only sees the flagged proposals and gets no curator"
            " control",
        )
        check(
            consent_page(keeper)[0] and log_entries(keeper) == log_entries(curator) > 0,
            "and gets the form on Special:BenangMerahConsent and reads the consent log",
        )
        check(
            rights(admin) == set() and rights(curator) == both and refused(admin),
            "a wiki that takes the curator right from administrators takes the consent right"
            " with it, and Special:BenangMerahConsent refuses Admin, while Curator keeps both",
            f"Admin: {sorted(rights(admin))}, Curator: {sorted(rights(curator))}",
        )
    finally:
        other_settings(work, None)
    check(rights(admin) == both, "with the wiki's own settings back, Admin holds both again")


def check_answer_script(base: str, mw: Path, work: Path, credentials: dict[str, str]) -> None:
    """recordConsentAnswers.php reads with the templates as they are now only what
    nothing else can tell, unless a page is named: by default it skips a revision
    saved since Benang Merah records answers that has none."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    writer = Session(base)
    writer.login(credentials["WRITER_USER"], credentials["WRITER_PASS"])
    title = f"User:{credentials['WRITER_USER']}/Smoke_test_page_without_an_answer"
    listed = work / "smoke.answer-pages.txt"

    def run(*args: str) -> str:
        return run_maintenance(mw, "BenangMerah:recordConsentAnswers", *args).stdout

    def clean_up() -> None:
        other_settings(work, None)
        listed.unlink(missing_ok=True)
        delete_pages(admin, title)

    clean_up()
    try:
        # Saved outside the proposal namespaces, in neither consent category, the page
        # gets no answer; then the setting names its namespace, as a wiki may.
        answer = writer.api(
            action="edit",
            title=title,
            text="Smoke test: a page saved without an answer.",
            summary="Smoke test: write a page outside the proposal namespaces",
            token=writer.token(),
        )
        check(
            "newrevid" in answer.get("edit", {}),
            "Writer saves a page in their user space",
            str(answer),
        )
        other_settings(work, {"BenangMerahProposalNamespaces": ["WikithonResponse", 2]})
        output = run()
        skipped = re.search(
            r"saved since Benang Merah records answers, without one: (\d+)\.", output
        )
        check(
            skipped is not None and int(skipped.group(1)) >= 1 and "Warning: " not in output,
            "by default, recordConsentAnswers.php skips a revision saved since answers are"
            " recorded that has none, and says so",
            output[-600:],
        )
        listed.write_text(f"{title}\n", encoding="utf-8")
        output = run("--pages", str(listed))
        check(
            "Warning: " in output and "Pages: 1. Revisions recorded: 1." in output,
            "named with --pages, the page's revision is read with the templates as they are now,"
            " after a warning that says so",
            output[-600:],
        )
        output = run("--pages", str(listed))
        check(
            "Revisions recorded: 0." in output,
            "an answer once recorded is kept: named again, nothing is recorded",
            output[-600:],
        )
    finally:
        # A failure above is the one to report.
        with contextlib.suppress(SystemExit):
            clean_up()


def page_text(session: Session, title: str) -> str:
    """The wikitext of a page's latest revision, or "" without a page."""
    page = session.api(
        action="query", prop="revisions", titles=title, rvprop="content", rvslots="main"
    )["query"]["pages"][0]
    if "revisions" not in page:
        return ""
    return page["revisions"][0]["slots"]["main"]["content"]


def first_author(session: Session, title: str) -> str:
    """Who made the first revision of a page."""
    page = session.api(
        action="query", prop="revisions", titles=title, rvprop="user", rvdir="newer", rvlimit="1"
    )["query"]["pages"][0]
    return page.get("revisions", [{}])[0].get("user", "")


def categories_of(session: Session, title: str) -> list[str]:
    """The categories a page is in, as its category links say."""
    page = session.api(action="query", prop="categories", titles=title, cllimit="50")["query"][
        "pages"
    ][0]
    return [category["title"] for category in page.get("categories", [])]


def other_settings(work: Path, values: dict | None) -> None:
    """Settings for which proposals are used, which LocalSettings.dev.php reads
    instead of its own; None for its own."""
    path = work / CONSENT_SETTINGS
    if values is None:
        path.unlink(missing_ok=True)
    else:
        path.write_text(json.dumps(values), encoding="utf-8")


def write_proposal(
    session: Session,
    title: str,
    wikithon: str,
    words: str,
    summary: str,
    consent: str = "yes",
    age_band: str = "",
) -> int:
    """A proposal in Indonesian whose writer says yes, unless told otherwise, and
    gives an age band if one is given; the id of the revision it makes."""
    params = {
        "wikithon": wikithon,
        "title_id": "Usulan sintetis",
        "text_id": f"{words}.",
        "consent": consent,
        "synthetic": "yes",
    }
    if age_band:
        params["age_band"] = age_band
    text = "{{WikithonResponse\n" + "".join(f"|{k}={v}\n" for k, v in params.items()) + "}}"
    answer = session.api(
        action="edit", title=title, text=text, summary=summary, token=session.token()
    )
    if "newrevid" not in answer.get("edit", {}):
        raise SystemExit(f"FAILED: {summary}: {answer}")
    return int(answer["edit"]["newrevid"])


def made_now() -> str:
    """A result's generated_at for one made now, a little after the pages it names
    were saved: a result made before results named revisions counts only pages,
    and quotes only revisions, older than itself."""
    return datetime.fromtimestamp(time.time() + 2, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def pinned_to(session: Session, *titles: str) -> dict[str, dict[str, int]]:
    """The page and the latest revision of each page, as a result names them."""
    return {
        title: {"page_id": int(info["pageid"]), "revision_id": int(info["lastrevid"])}
        for title, info in zip(titles, page_info(session, *titles), strict=True)
    }


def import_result(
    mw: Path,
    root: Path,
    work: Path,
    wikithon: str,
    proposals: dict[str, str],
    revisions: dict[str, dict[str, int]] | None = None,
) -> None:
    """The example result, made over for another Wikithon and other proposals,
    as if a round made it now; with the page and revision of some of them."""
    example = (root / "docs/examples/clusters.json").read_text(encoding="utf-8")
    for old, new in proposals.items():
        example = example.replace(old, new)
    result = json.loads(example)
    result["wikithon"]["id"] = wikithon
    result["generated_at"] = made_now()
    if revisions:
        result["revisions"] = revisions
    path = work / "smoke.clusters.json"
    path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    run_maintenance(mw, "BenangMerah:importClusters", str(path))
    path.unlink()
    run_maintenance(mw, "runJobs")


def export_wikithon(mw: Path, wikithon: str, *args: str) -> subprocess.CompletedProcess:
    """exportResponses.php for one Wikithon, which may fail."""
    return subprocess.run(
        [
            "php",
            "maintenance/run.php",
            "BenangMerah:exportResponses",
            "--wikithon",
            wikithon,
            *args,
        ],
        cwd=mw,
        capture_output=True,
        text=True,
        check=False,
    )


def records_of(answer: subprocess.CompletedProcess) -> list[dict]:
    """The records an export wrote to standard output."""
    return [json.loads(line) for line in answer.stdout.splitlines() if line.strip()]


def check_proposal_pages(
    base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str], smw: bool
) -> None:
    """Only proposal pages are proposals: a user page that carries the Wikithon
    property is neither exported, named nor quoted."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    writer = Session(base)
    writer.login(credentials["WRITER_USER"], credentials["WRITER_PASS"])
    anon = Session(base)
    user_page = f"User:{credentials['WRITER_USER']}/Smoke_test_user_proposal"
    path = f"Special:BenangMerah/{PAGES_WIKITHON}"

    def clean_up() -> None:
        other_settings(work, None)
        for title in (SCOPE_PAGE, user_page, PAGES_RESULT_PAGE):
            admin.api(
                action="delete", title=title, reason="Smoke test: clean up", token=admin.token()
            )

    def view() -> str:
        status, _, html = anon.get("index.php", title=path, uselang="en")
        if status != 200:
            raise SystemExit(f"FAILED: {path} answered {status}")
        return html

    clean_up()
    try:
        write_proposal(
            writer, SCOPE_PAGE, PAGES_WIKITHON, SCOPE_WORDS, "Smoke test: write a proposal"
        )
        write_proposal(
            writer,
            user_page,
            PAGES_WIKITHON,
            USER_WORDS,
            "Smoke test: use the response template on a user page",
        )
        run_maintenance(mw, "runJobs")
        import_result(
            mw,
            root,
            work,
            PAGES_WIKITHON,
            {QUOTED_RESPONSE: user_page, "WikithonResponse:Contoh_konselor_teman": SCOPE_PAGE},
        )
        html = view()
        check(
            WITHDRAWN in html
            and USER_WORDS not in html
            and not names(html, user_page)
            and names(html, SCOPE_PAGE),
            "Special:BenangMerah neither quotes nor names a user page that carries the Wikithon"
            " property, and names the proposal next to it",
        )
        if smw:
            answer = export_wikithon(mw, PAGES_WIKITHON, "--verbose")
            check(
                answer.returncode == 0
                and [record["id"] for record in records_of(answer)] == [SCOPE_PAGE]
                and "Proposal pages: the pages in WikithonResponse." in answer.stderr
                and "Other pages that carry the Wikithon property, not read: 1" in answer.stderr
                and f"not a proposal page: {user_page}" in answer.stderr,
                "exportResponses.php exports the proposal, and leaves the user page out and"
                " only counts it",
                answer.stderr.strip()[-400:],
            )

        # A wiki says which namespaces hold its proposals, by name or by number.
        other_settings(work, {"BenangMerahProposalNamespaces": ["WikithonResponse", 2]})
        html = view()
        check(
            (USER_WORDS in html if smw else ELSEWHERE in html)
            and names(html, user_page)
            and names(html, SCOPE_PAGE)
            and WITHDRAWN not in html,
            "once the setting names the User namespace too, by its number, Special:BenangMerah "
            + ("quotes" if smw else "links to")
            + " the user page",
        )
        if smw:
            answer = export_wikithon(mw, PAGES_WIKITHON)
            check(
                sorted(record["id"] for record in records_of(answer))
                == sorted([SCOPE_PAGE, user_page])
                and "Other pages that carry the Wikithon property, not read: 0" in answer.stderr,
                "and exportResponses.php exports it",
                answer.stderr.strip()[-400:],
            )

        # A category narrows the namespaces down. The template puts every page
        # that uses it in Category:WikithonResponse; no proposal is in Category:Wikithon.
        other_settings(work, {"BenangMerahProposalCategory": "Category:WikithonResponse"})
        html = view()
        check(
            names(html, SCOPE_PAGE) and not names(html, user_page) and SETTINGS_ERROR not in html,
            "with the category the template adds, Special:BenangMerah still names the proposal,"
            " and still not the user page, though the template put it in that category too",
        )
        other_settings(work, {"BenangMerahProposalCategory": "Wikithon"})
        html = view()
        check(
            not names(html, SCOPE_PAGE) and not names(html, user_page) and SCOPE_WORDS not in html,
            "with a category the proposal is not in, Special:BenangMerah does not name it",
        )
        if smw:
            answer = export_wikithon(mw, PAGES_WIKITHON)
            check(
                answer.returncode == 0
                and not records_of(answer)
                and "Proposal pages: the pages in WikithonResponse that are in Category:Wikithon."
                in answer.stderr
                and "Other pages that carry the Wikithon property, not read: 2" in answer.stderr,
                "nor does exportResponses.php export it: it counts both pages as not read",
                answer.stderr.strip()[-400:],
            )

        # A setting that cannot be used keeps every proposal out and stops the
        # export, saying why, as a consent setting does.
        for values, problem in (
            (
                {"BenangMerahProposalNamespaces": ["WikithonResponse", "Usulan"]},
                "which is not a namespace on this wiki",
            ),
            (
                {"BenangMerahProposalNamespaces": 3002},
                "must list the namespaces that hold proposal pages",
            ),
            (
                {"BenangMerahProposalCategory": "Smoke test category without a page"},
                "which has no page on this wiki",
            ),
        ):
            [(name, value)] = values.items()
            setting = f"$wg{name}"
            other_settings(work, values)
            html = view()
            check(
                SETTINGS_ERROR in html
                and setting in html
                and problem in html
                and not names(html, SCOPE_PAGE)
                and SCOPE_WORDS not in html,
                f"while {setting} is {json.dumps(value)}, Special:BenangMerah names no proposal"
                " and says the setting is not usable",
            )
            if smw:
                output = work / "pages-export.jsonl"
                answer = export_wikithon(mw, PAGES_WIKITHON, "--output", str(output))
                check(
                    answer.returncode != 0
                    and not answer.stdout.strip()
                    and not output.exists()
                    and "The export stopped before reading any proposal" in answer.stderr
                    and setting in answer.stderr
                    and problem in answer.stderr,
                    f"exportResponses.php stops, writes nothing and says {setting} is not usable",
                    answer.stderr.strip()[-300:],
                )
    finally:
        # A failure above is the one to report.
        with contextlib.suppress(SystemExit):
            clean_up()


def check_reviewed(
    base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str], smw: bool
) -> None:
    """Where Approved Revs reviews a proposal's page, Benang Merah uses the
    revision a reviewer accepted, its words and its consent, also while a later
    edit waits for review, and a no in that edit counts at once."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    writer = Session(base)
    writer.login(credentials["WRITER_USER"], credentials["WRITER_PASS"])
    classmate = Session(base)
    classmate.login(credentials["CLASSMATE_USER"], credentials["CLASSMATE_PASS"])
    anon = Session(base)
    path = f"Special:BenangMerah/{REVIEW_WIKITHON}"

    def clean_up() -> None:
        for title in (REVIEWED_PAGE, REVIEW_RESULT_PAGE):
            admin.api(
                action="delete", title=title, reason="Smoke test: clean up", token=admin.token()
            )

    def write(
        words: str, summary: str, consent: str = "yes", session: Session | None = None
    ) -> int:
        return write_proposal(
            session or writer, REVIEWED_PAGE, REVIEW_WIKITHON, words, summary, consent
        )

    def approve(revision: int) -> None:
        """Admin, who has the approverevisions right, approves a revision."""
        answer = admin.api(action="approve", revid=str(revision), token=admin.token())
        check(
            answer.get("approve", {}).get("result") == "Revision was successfully approved.",
            "an administrator approves the revision through Approved Revs' API",
            json.dumps(answer)[:300],
        )
        run_maintenance(mw, "runJobs")

    def view() -> str:
        status, _, html = anon.get("index.php", title=path, uselang="en")
        if status != 200:
            raise SystemExit(f"FAILED: {path} answered {status}")
        return html

    def shown(words: str, other: str, when: str) -> None:
        """Quoted with the words a reviewer accepted, never with the other version."""
        html = view()
        check(
            (words in html and other not in html if smw else ELSEWHERE in html)
            and names(html, REVIEWED_PAGE)
            and WITHDRAWN not in html,
            f"{when}, Special:BenangMerah "
            + ("quotes the words a reviewer accepted" if smw else "links to the proposal"),
        )

    def withdrawn(when: str) -> None:
        html = view()
        check(
            WITHDRAWN in html
            and FIRST_WORDS not in html
            and SECOND_WORDS not in html
            and not names(html, REVIEWED_PAGE),
            f"{when}, Special:BenangMerah says the proposal was withdrawn, without its words"
            " or its name",
        )

    def changed(when: str) -> None:
        html = view()
        check(
            CHANGED in html
            and FIRST_WORDS not in html
            and SECOND_WORDS not in html
            and names(html, REVIEWED_PAGE)
            and WITHDRAWN not in html,
            f"{when}, Special:BenangMerah links to the proposal as changed since the last"
            " round, without its words",
        )

    def exported(words: str, pending: int, revision: int, when: str) -> None:
        answer = export_wikithon(mw, REVIEW_WIKITHON)
        records = records_of(answer)
        check(
            answer.returncode == 0
            and [record["id"] for record in records] == [REVIEWED_PAGE]
            and records[0]["text"].get("id") == f"{words}."
            and records[0].get("revision_id") == revision
            and records[0].get("page_id")
            == pinned_to(admin, REVIEWED_PAGE)[REVIEWED_PAGE]["page_id"]
            and "Reviewed revisions, through Approved Revs:" in answer.stderr
            and f"while a later edit waits for review: {pending}\n" in answer.stderr,
            f"{when}, exportResponses.php exports the words a reviewer accepted, with their"
            f" page and revision, and counts {pending} from an older accepted revision",
            answer.stderr.strip()[-400:],
        )

    def left_out(reason: str, when: str) -> None:
        answer = export_wikithon(mw, REVIEW_WIKITHON, "--verbose")
        check(
            answer.returncode == 0
            and not answer.stdout.strip()
            and "Left out: 1 (" in answer.stderr
            and f"{reason}: {REVIEWED_PAGE}" in answer.stderr,
            f"{when}, exportResponses.php leaves the proposal out, as {reason}",
            answer.stderr.strip()[-300:],
        )

    clean_up()
    try:
        first = write(FIRST_WORDS, "Smoke test: write a proposal that a reviewer has to accept")
        run_maintenance(mw, "runJobs")
        # A round read the proposal before any review, as an export on a wiki
        # without review would have; the result names its page and revision.
        import_result(
            mw,
            root,
            work,
            REVIEW_WIKITHON,
            {QUOTED_RESPONSE: REVIEWED_PAGE},
            pinned_to(admin, REVIEWED_PAGE),
        )
        withdrawn("before a reviewer accepts it")
        if smw:
            left_out("not reviewed yet", "before a reviewer accepts it")

        approve(first)
        shown(FIRST_WORDS, SECOND_WORDS, "once a reviewer accepts it")
        if smw:
            exported(FIRST_WORDS, 0, first, "once a reviewer accepts it")

        # No job runs between an edit and the view that follows it: the words a
        # reviewer accepted stay in use at once, and the new ones are not used.
        write(SECOND_WORDS, "Smoke test: change the proposal")
        shown(FIRST_WORDS, SECOND_WORDS, "as soon as its author changes it, while the change waits")
        if smw:
            exported(FIRST_WORDS, 1, first, "while the change waits for a reviewer")

        # A no needs no reviewer: it counts at once, even in an edit that waits.
        write(SECOND_WORDS, "Smoke test: say no in a change that waits", consent="no")
        withdrawn("as soon as its author says no in a change that waits for a reviewer")
        if smw:
            left_out("opted out", "while the author's no waits for a reviewer")
        # And it stays: only the author gives the yes again, in an edit that waits too.
        write(SECOND_WORDS, "Smoke test: say yes on someone else's page", session=classmate)
        withdrawn("when another user then says yes in another change that waits")
        if smw:
            left_out(
                "consent not given by the author", "while another user's yes waits for a reviewer"
            )
        write(SECOND_WORDS, "Smoke test: say no again", consent="no")

        write(FIRST_WORDS, "Smoke test: undo the changes")
        run_maintenance(mw, "runJobs")
        shown(FIRST_WORDS, SECOND_WORDS, "once the changes are undone")
        if smw:
            exported(FIRST_WORDS, 1, first, "once the changes are undone")

        second = write(SECOND_WORDS, "Smoke test: change the proposal again")
        shown(FIRST_WORDS, SECOND_WORDS, "when its author changes it again")
        # Once a reviewer accepts the change, its words are the ones to use, but
        # the engine has not screened them: the views link to the proposal until a
        # new round names the accepted revision. The export uses them at once.
        approve(second)
        changed("once a reviewer accepts the change, until a new round")
        if smw:
            exported(SECOND_WORDS, 0, second, "once a reviewer accepts the change")
        # Approving a revision saved earlier leaves Semantic MediaWiki's data for
        # the page with the words approved before (Approved Revs 2.4.2 and
        # Semantic MediaWiki 7.4). Benang Merah reads the approved revision
        # itself, so the new words show without rebuilding that data.
        import_result(
            mw,
            root,
            work,
            REVIEW_WIKITHON,
            {QUOTED_RESPONSE: REVIEWED_PAGE},
            pinned_to(admin, REVIEWED_PAGE),
        )
        shown(SECOND_WORDS, FIRST_WORDS, "once a new round names it, without a rebuild")
    finally:
        # A failure above is the one to report.
        with contextlib.suppress(SystemExit):
            clean_up()


def check_pinned(
    base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str], smw: bool
) -> None:
    """A result names each proposal's page by its id and the revision the engine
    screened. The views quote the proposal only while it still says that, find
    it wherever it is moved, and never take another page at its title for it."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    writer = Session(base)
    writer.login(credentials["WRITER_USER"], credentials["WRITER_PASS"])
    anon = Session(base)
    path = f"Special:BenangMerah/{PIN_WIKITHON}"

    def clean_up() -> None:
        delete_pages(admin, PINNED_PAGE, PINNED_MOVED, PIN_RESULT_PAGE)

    def write(words: str, summary: str) -> None:
        write_proposal(writer, PINNED_PAGE, PIN_WIKITHON, words, summary)

    def new_round() -> None:
        """A result that names the page's latest revision, as a round would."""
        import_result(
            mw,
            root,
            work,
            PIN_WIKITHON,
            {QUOTED_RESPONSE: PINNED_PAGE},
            pinned_to(admin, PINNED_PAGE),
        )

    def view() -> str:
        status, _, html = anon.get("index.php", title=path, uselang="en")
        if status != 200:
            raise SystemExit(f"FAILED: {path} answered {status}")
        return html

    def quoted(title: str, when: str) -> None:
        html = view()
        check(
            (PINNED_WORDS in html if smw else ELSEWHERE in html)
            and CHANGED not in html
            and names(html, title)
            and WITHDRAWN not in html,
            f"{when}, Special:BenangMerah "
            + ("quotes the words the engine screened" if smw else "links to the proposal"),
        )

    def changed(when: str) -> None:
        html = view()
        check(
            CHANGED in html
            and PINNED_WORDS not in html
            and PINNED_EDITED not in html
            and names(html, PINNED_PAGE)
            and WITHDRAWN not in html,
            f"{when}, Special:BenangMerah links to the proposal as changed since the last"
            " round, without the old words or the new",
        )

    def withdrawn(when: str) -> None:
        html = view()
        check(
            WITHDRAWN in html
            and PINNED_WORDS not in html
            and not names(html, PINNED_PAGE)
            and not names(html, PINNED_MOVED),
            f"{when}, Special:BenangMerah says the proposal was withdrawn, without its words"
            " or its name",
        )

    clean_up()
    try:
        write(PINNED_WORDS, "Smoke test: write a proposal")
        run_maintenance(mw, "runJobs")
        new_round()
        check(
            latest_revision(anon, PIN_RESULT_PAGE)["data"].get("revisions")
            == pinned_to(admin, PINNED_PAGE),
            "the result page keeps the page and the revision that the result names",
        )
        quoted(PINNED_PAGE, "once a round names the proposal's page and revision")

        # No job runs between an edit and the view that follows it.
        write(PINNED_EDITED, "Smoke test: change the proposal after the round")
        changed("as soon as its author changes it after the round")
        write(PINNED_WORDS, "Smoke test: change it back")
        quoted(PINNED_PAGE, "once its words are again the ones the engine screened")

        answer = admin.api(
            action="move",
            to=PINNED_MOVED,
            reason="Smoke test: move a proposal",
            noredirect="1",
            token=admin.token(),
            **{"from": PINNED_PAGE},
        )
        check("move" in answer, "an admin moves the proposal, leaving no redirect")
        quoted(PINNED_MOVED, "once its page is moved, which keeps its id")

        delete_pages(admin, PINNED_MOVED)
        withdrawn("once its page is deleted")
        write(PINNED_WORDS, "Smoke test: a new page at the proposal's first title")
        run_maintenance(mw, "runJobs")
        withdrawn("when a new page with the same words is created at its title")
        new_round()
        quoted(PINNED_PAGE, "once a new round names the new page")
    finally:
        # A failure above is the one to report.
        with contextlib.suppress(SystemExit):
            clean_up()


def with_controls(text: str, first: str, last: str = "") -> str:
    """The text with a direction control inside its first word, and another
    inside its last word or number."""
    words = list(re.finditer(r"\w{2,}", text))
    head, tail = words[0].start() + 1, words[-1].start() + 1
    if not last:
        return text[:head] + first + text[head:]
    return text[:head] + first + text[head:tail] + last + text[tail:]


def content_of(html: str) -> str:
    """The part of a page that MediaWiki fills with the page's content."""
    start = max(html.find('id="mw-content-text"'), 0)
    end = html.find('class="printfooter"', start)
    return html[start : end if end > 0 else len(html)]


def check_direction_controls(
    base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str], smw: bool
) -> None:
    """No view shows a direction control from a proposal's page or a result, so a
    right to left override cannot show a word or a number backwards; each such
    text is isolated from the words around it; and a curator's label or note is
    saved without them, as is the edit summary."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    writer = Session(base)
    writer.login(credentials["WRITER_USER"], credentials["WRITER_PASS"])
    anon = Session(base)
    controls = list(DIRECTION_CONTROLS)
    shown_title = "".join(ch for ch in DIRECTION_PAGE if ch not in DIRECTION_CONTROLS)
    shown_title = shown_title.replace("_", " ")

    def clean_up() -> None:
        for title in (DIRECTION_PAGE, DIRECTION_RESULT_PAGE, DIRECTION_ISSUE_PAGE):
            admin.api(
                action="delete", title=title, reason="Smoke test: clean up", token=admin.token()
            )

    def view(session: Session, title: str, **params: str) -> str:
        status, _, html = session.get("index.php", title=title, uselang="en", **params)
        if status != 200:
            raise SystemExit(f"FAILED: {title} answered {status}")
        return content_of(html)

    clean_up()
    try:
        # The author's own words and Indonesian version, each with controls inside a
        # word and a number, on a page whose title holds controls too.
        params = {
            "wikithon": DIRECTION_WIKITHON,
            "title_jv": "Usulan sintetis",
            "text_jv": with_controls(DIRECTION_WORDS, "\u202e", "\u2066"),
            "title_id": "Usulan sintetis",
            "text_id": with_controls(DIRECTION_GLOSS, "\u200f", "\u2068"),
            "consent": "yes",
            "synthetic": "yes",
        }
        text = "{{WikithonResponse\n" + "".join(f"|{k}={v}\n" for k, v in params.items()) + "}}"
        answer = writer.api(
            action="edit",
            title=DIRECTION_PAGE,
            text=text,
            summary="Smoke test: a proposal with direction controls",
            token=writer.token(),
        )
        if "newrevid" not in answer.get("edit", {}):
            raise SystemExit(f"FAILED: could not write {DIRECTION_PAGE}: {answer}")

        # A result edited by hand, with controls in its question, a label, a keyword,
        # a note and a flag's detail. Every one of the twelve is somewhere.
        example = json.loads((root / "docs/examples/clusters.json").read_text(encoding="utf-8"))
        result = json.loads(json.dumps(example).replace(QUOTED_RESPONSE, DIRECTION_PAGE))
        result["wikithon"]["id"] = DIRECTION_WIKITHON
        result["generated_at"] = made_now()
        question = dict(result["wikithon"]["question"])
        result["wikithon"]["question"] = {
            "en": with_controls(question["en"], "\u202b", "\u202c"),
            "id": with_controls(question["id"], "\u202d", "\u2067"),
        }
        entry = result["groups"][0]
        label = entry["label"]["text"]["id"]
        entry["label"]["text"]["id"] = with_controls(label, "\u202a", "\u2069")
        keyword = entry["keywords"][0]
        entry["keywords"][0] = with_controls(keyword, "\u200e")
        note = "Catatan sintetis untuk kelas 24"
        entry["curation"] = {
            "status": "auto",
            "priority": True,
            "note": with_controls(note, "\u061c"),
        }
        detail = result["flags"][0]["detail"]
        result["flags"][0]["detail"] = with_controls(detail, "\u202e")
        stored = json.dumps(result, ensure_ascii=False)
        check(
            all(control in stored + text + DIRECTION_PAGE for control in controls),
            "the proposal and the result hold each of the twelve direction controls",
        )
        result_file = work / "direction.clusters.json"
        result_file.write_text(stored, encoding="utf-8")
        run_maintenance(mw, "BenangMerah:importClusters", str(result_file))
        result_file.unlink()
        answer = admin.api(
            action="edit",
            title=DIRECTION_ISSUE_PAGE,
            text=f"{{{{#benangmerah:{DIRECTION_WIKITHON}}}}}\n\nEverything here is synthetic.",
            summary="Smoke test: embed a result with direction controls",
            token=admin.token(),
        )
        if "newrevid" not in answer.get("edit", {}):
            raise SystemExit(f"FAILED: could not write {DIRECTION_ISSUE_PAGE}: {answer}")
        run_maintenance(mw, "runJobs")

        path = f"Special:BenangMerah/{DIRECTION_WIKITHON}"
        pages = {
            "the result view": view(anon, path),
            "the curator view": view(curator, path),
            "the page of the group's proposals": view(anon, path, **{"bm-members": "g1"}),
            "the result page": view(anon, DIRECTION_RESULT_PAGE),
            "the page that embeds the result": view(anon, DIRECTION_ISSUE_PAGE),
            "the list of results": view(anon, "Special:BenangMerah"),
        }
        for what, html in pages.items():
            found = sorted({f"U+{ord(ch):04X}" for ch in html if ch in DIRECTION_CONTROLS})
            check(not found, f"{what} shows no direction control", ", ".join(found))

        reader = unescape(pages["the result view"])
        texts = {
            "the question": question["en"],
            "its other language": question["id"],
            "the label": label,
            "the keyword": keyword,
            "the note": note,
            "the proposal's title": shown_title,
        }
        missing = [what for what, value in texts.items() if value not in reader]
        curated = unescape(pages["the curator view"])
        if detail not in curated:
            missing.append("the flag's detail, on the curator view")
        check(
            not missing,
            "the result view shows the question, label, keyword, note and proposal title, and"
            " the curator view the flag detail, as stored, in the same order, without the"
            " controls",
            ", ".join(missing),
        )
        isolated = {
            "the question": f'<q lang="en" dir="auto">{question["en"]}</q>',
            "the label": f'<span lang="id" dir="auto">{label}</span>',
            "the keyword": f'<bdi lang="id">{keyword}</bdi>',
            "the note": f'<span class="ext-benangmerah-note-text" dir="auto">{note}</span>',
        }
        missing = [what for what, value in isolated.items() if value not in reader]
        if f'<bdi lang="en">{detail}</bdi>' not in curated:
            missing.append("the flag's detail, on the curator view")
        if not re.search(rf'<a [^>]*dir="auto"[^>]*>{re.escape(shown_title)}</a>', reader):
            missing.append("the proposal's title")
        check(
            not missing,
            "each text from the result or a page is isolated, in an element of its own with"
            ' dir="auto" or in bdi',
            ", ".join(missing),
        )
        if smw:
            check(
                DIRECTION_WORDS in reader and DIRECTION_GLOSS in reader,
                "the proposal is quoted, with its author's Indonesian version, in the order its"
                " page stores them, without the controls",
            )
        else:
            check(
                ELSEWHERE in reader and DIRECTION_WORDS not in reader,
                "without Semantic MediaWiki, the view links to the proposal instead",
            )
        check(
            label in unescape(pages["the result page"])
            and label in unescape(pages["the page that embeds the result"])
            and note in unescape(pages["the page that embeds the result"])
            and question["en"] in unescape(pages["the list of results"])
            and shown_title in unescape(pages["the page of the group's proposals"]),
            "the result page, the embed, the list of results and the page of a group's"
            " proposals show the same texts without the controls",
        )
        forms = unescape(pages["the curator view"])
        check(
            f'value="{label}"' in forms and f">{note}</textarea>" in forms,
            "the curator's form shows the label and the note as the view does",
        )

        # A curator's label and note are saved without the controls.
        before = latest_revision(curator, DIRECTION_RESULT_PAGE)
        renamed = with_controls("arah tulisan sintetis", "\u202e", "\u2067")
        curator.api(
            action="benangmerah",
            wikithon=DIRECTION_WIKITHON,
            op="rename",
            group="g1",
            lang="id",
            label=renamed,
            baserevid=str(before["revid"]),
            token=curator.token(),
        )
        after = latest_revision(curator, DIRECTION_RESULT_PAGE)
        check(
            after["revid"] > before["revid"]
            and group(after, "g1")["label"]["text"] == {"id": "arah tulisan sintetis"}
            and "arah tulisan sintetis" in after["comment"]
            and not any(ch in DIRECTION_CONTROLS for ch in after["comment"]),
            "a curator's label is saved without the controls, and so is the edit summary",
            json.dumps(group(after, "g1").get("label"), ensure_ascii=False),
        )
        curator.api(
            action="benangmerah",
            wikithon=DIRECTION_WIKITHON,
            op="note",
            group="g1",
            note=with_controls("Baca lagi kelas 24", "\u2067", "\u202e"),
            baserevid=str(after["revid"]),
            token=curator.token(),
        )
        noted = latest_revision(curator, DIRECTION_RESULT_PAGE)
        check(
            group(noted, "g1").get("curation", {}).get("note") == "Baca lagi kelas 24",
            "a curator's note is saved without the controls",
            json.dumps(group(noted, "g1").get("curation"), ensure_ascii=False),
        )
    finally:
        # A failure above is the one to report.
        with contextlib.suppress(SystemExit):
            clean_up()


def marks(entry: dict) -> set[str]:
    """The borderline marks of a group in a result: split, join, both or none."""
    found = entry.get("borderline", {})
    return {kind for kind in ("split", "join") if found.get(kind) is True}


def said_marks(html: str) -> set[str]:
    """The borderline marks that a part of a view explains."""
    return {kind for kind in ("split", "join") if BORDERLINE_SAYS[kind] in html}


def check_borderline(
    base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str]
) -> None:
    """Every view that lists or shows a group shows the engine's borderline mark,
    in words, with what to check, and hides, moves or changes no group because
    of it. A result without the field (schema 1.0) shows no mark."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    anon = Session(base)

    def clean_up() -> None:
        for title in (BORDERLINE_RESULT_PAGE, SCHEMA_10_RESULT_PAGE, BORDERLINE_ISSUE_PAGE):
            admin.api(
                action="delete", title=title, reason="Smoke test: clean up", token=admin.token()
            )

    def view(session: Session, title: str, lang: str = "en", **params: str) -> str:
        status, _, html = session.get("index.php", title=title, uselang=lang, **params)
        if status != 200:
            raise SystemExit(f"FAILED: {title} answered {status}")
        return html

    def rows(html: str) -> dict[str, str]:
        """Each row of the table of groups on a result page, by group id."""
        return dict(re.findall(r"<tr><td>(g\d+)</td>(.*?)</tr>", html, re.DOTALL))

    def head(html: str, gid: str) -> str:
        """The head of a group's card: its label and its status chips, without
        the groups merged into it, which carry marks of their own."""
        card = section(html, gid)
        return card[: card.find("</ul>")]

    def options(html: str) -> dict[str, str]:
        """Each choice of the merge menu, by group id, with its end tag."""
        return {
            gid: text + "</option>"
            for gid, text in re.findall(r'<option value="(g\d+)">(.*?)</option>', html)
        }

    # The engine's own result: whatever this CPU marked, each group shows its marks.
    engine = latest_revision(anon, SYNTHETIC_RESULT_PAGE)["data"]
    top = [entry for entry in engine["groups"] if status_of(entry) != "merged"]
    html = view(anon, f"Special:BenangMerah/{SYNTHETIC}")
    wrong = [
        entry["id"]
        for entry in top[:50]
        if said_marks(section(html, entry["id"])) != marks(entry)
        or (BORDERLINE_CHIP in head(html, entry["id"])) != bool(marks(entry))
    ]
    check(
        not wrong,
        f"each group of the engine's result shows the borderline marks this CPU gave it"
        f" ({sum(1 for entry in top if marks(entry))} of {len(top)} marked)",
        ", ".join(wrong),
    )

    clean_up()
    try:
        # A copy of it with chosen marks and no curator decisions: none on the
        # first group, then split, join, and both on the only priority group,
        # which the embed shows.
        data = json.loads(json.dumps(engine))
        data["wikithon"]["id"] = BORDERLINE_WIKITHON
        top = data["groups"]
        chosen = {1: {"split"}, 2: {"join"}, 3: {"split", "join"}}
        for index, entry in enumerate(top):
            kinds = chosen.get(index, set())
            entry["borderline"] = {"split": "split" in kinds, "join": "join" in kinds}
            entry["curation"] = {"status": "auto", "priority": index == 3}
        path = work / "borderline.clusters.json"
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        run_maintenance(mw, "BenangMerah:importClusters", str(path))
        path.unlink()
        answer = admin.api(
            action="edit",
            title=BORDERLINE_ISSUE_PAGE,
            text=f"{{{{#benangmerah:{BORDERLINE_WIKITHON}}}}}\n\nEverything here is synthetic.",
            summary="Smoke test: embed a result with borderline groups",
            token=admin.token(),
        )
        if "newrevid" not in answer.get("edit", {}):
            raise SystemExit(f"FAILED: could not write {BORDERLINE_ISSUE_PAGE}: {answer}")
        run_maintenance(mw, "runJobs")
        ids = [entry["id"] for entry in top]
        marked = {entry["id"]: marks(entry) for entry in top}
        special = f"Special:BenangMerah/{BORDERLINE_WIKITHON}"

        html = view(anon, special)
        wrong = [
            gid
            for gid in ids[:50]
            if said_marks(section(html, gid)) != marked[gid]
            or (BORDERLINE_CHIP in head(html, gid)) != bool(marked[gid])
            or (BORDERLINE_SAYS["hint"] in section(html, gid)) != bool(marked[gid])
        ]
        check(
            not wrong,
            "the result view marks exactly the borderline groups, says for each whether it"
            " would split or take in more proposals and what to check, and that it is a hint",
            ", ".join(wrong),
        )
        check(
            shown_groups(html) == ids[:50],
            "the marks hide and move no group: the view shows the groups in the result's order",
        )
        check(
            BORDERLINE_SAYS["id"] in view(anon, special, lang="id"),
            "the mark speaks Indonesian with uselang=id",
        )

        page = view(anon, BORDERLINE_RESULT_PAGE)
        table = rows(page)
        check(
            list(table) == ids
            and all((BORDERLINE_CHIP in table[gid]) == bool(marked[gid]) for gid in ids)
            and BORDERLINE_SAYS["legend"] in page,
            "the table of groups on the result page keeps every group in order, marks the"
            " borderline ones and says what the mark means",
        )

        both = ids[3]
        members = view(anon, special, **{"bm-members": both})
        merge = view(curator, special, **{"bm-merge": ids[0]})
        menu = options(merge)
        check(
            said_marks(members) == {"split", "join"}
            and all(
                (BORDERLINE_SAYS["option"] in menu.get(gid, "")) == bool(marked[gid])
                for gid in ids[1:]
            ),
            "the page of a group's proposals explains its mark, and the merge menu marks the"
            " borderline groups in words",
            json.dumps({gid: menu.get(gid) for gid in ids[1:5]}, ensure_ascii=False),
        )
        merge = view(curator, special, **{"bm-merge": both})
        check(
            said_marks(merge) == {"split", "join"},
            "the merge page of a borderline group explains its mark",
        )
        embed = view(anon, BORDERLINE_ISSUE_PAGE)
        check(
            embed.count(BORDERLINE_SAYS["embed"]) == 1,
            "the embed says that its borderline priority group may be drawn differently",
        )

        # The example result as schema 1.0, without the field: no group is marked.
        example = json.loads((root / "docs/examples/clusters.json").read_text(encoding="utf-8"))
        example["schema_version"] = "1.0"
        example["wikithon"]["id"] = SCHEMA_10_WIKITHON
        example.pop("chance", None)
        for entry in example["groups"]:
            entry.pop("borderline", None)
        path = work / "schema-1.0.clusters.json"
        path.write_text(json.dumps(example, ensure_ascii=False), encoding="utf-8")
        run_maintenance(mw, "BenangMerah:importClusters", str(path))
        path.unlink()
        shown = view(anon, f"Special:BenangMerah/{SCHEMA_10_WIKITHON}")
        page = view(anon, SCHEMA_10_RESULT_PAGE)
        check(
            'id="ext-benangmerah-g1"' in shown
            and "ext-benangmerah-borderline" not in shown + page
            and BORDERLINE_CHIP not in shown + page,
            "a schema 1.0 result, which has no borderline field, shows its groups without a mark",
        )
    finally:
        # A failure above is the one to report.
        with contextlib.suppress(SystemExit):
            clean_up()


def check_chance(base: str, mw: Path, work: Path, credentials: dict[str, str]) -> None:
    """Every view that lists a result's groups says above them, in one sentence,
    when the engine found the proposals no more alike than chance; curators also
    get the numbers, in a fold. The note hides, moves or changes no group, and a
    result whose check says otherwise, did not run or is not there shows none."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    anon = Session(base)
    special = f"Special:BenangMerah/{CHANCE_WIKITHON}"

    def clean_up() -> None:
        for title in (CHANCE_RESULT_PAGE, CHANCE_ISSUE_PAGE):
            admin.api(
                action="delete", title=title, reason="Smoke test: clean up", token=admin.token()
            )

    def view(session: Session, title: str, lang: str = "en", **params: str) -> str:
        status, _, html = session.get("index.php", title=title, uselang=lang, **params)
        if status != 200:
            raise SystemExit(f"FAILED: {title} answered {status}")
        return html

    def above(html: str, marker: str) -> bool:
        """Whether the note comes before ``marker``, the first group or the table of groups."""
        note, first = html.find(CHANCE_NOTE["en"]), re.search(marker, html)
        return note >= 0 and first is not None and note < first.start()

    # The engine's own result: whatever this CPU counted, the note follows its check.
    engine = latest_revision(anon, SYNTHETIC_RESULT_PAGE)["data"]
    found = engine.get("chance", {})
    says = found.get("available") is True and found.get("unrelated") is True
    counted = f"{found.get('at_or_above_floor')} pairs at the floor, {found.get('by_chance')}"
    check(
        view(anon, f"Special:BenangMerah/{SYNTHETIC}").count(CHANCE_NOTE["en"]) == int(says),
        f"the engine's result shows the chance note exactly when its check says so ({counted}"
        " by chance)",
    )

    def load(chance: dict | None) -> None:
        """Import the copy with ``chance``, or without the field, and run the job queue."""
        data = json.loads(json.dumps(engine))
        data["wikithon"]["id"] = CHANCE_WIKITHON
        # No curator decisions, so that each import replaces the one before.
        data.pop("curation", None)
        for entry in data["groups"]:
            entry["curation"] = {"status": "auto"}
        data.pop("chance", None)
        if chance is not None:
            data["chance"] = chance
        path = work / "chance.clusters.json"
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        imported = run_maintenance(mw, "BenangMerah:importClusters", str(path))
        path.unlink()
        # No purge: the job queue refreshes the page that embeds the result, as
        # it does for an edited template, and the embed reads the new revision
        # even though the import ran outside the web server and its caches.
        run_maintenance(mw, "runJobs")
        stored = latest_revision(admin, CHANCE_RESULT_PAGE)["data"].get("chance")
        check(
            stored == chance,
            "the result page holds the copy "
            + ("without the field" if chance is None else "with the check chosen for it"),
            f"it holds {stored}; the import said: {imported.stdout.strip()[-500:]}",
        )

    clean_up()
    try:
        load(CHANCE_CHECK)
        answer = admin.api(
            action="edit",
            title=CHANCE_ISSUE_PAGE,
            text=f"{{{{#benangmerah:{CHANCE_WIKITHON}}}}}\n\nEverything here is synthetic.",
            summary="Smoke test: embed a result whose proposals look no more alike than chance",
            token=admin.token(),
        )
        if "newrevid" not in answer.get("edit", {}):
            raise SystemExit(f"FAILED: could not write {CHANCE_ISSUE_PAGE}: {answer}")
        run_maintenance(mw, "runJobs")
        ids = [entry["id"] for entry in engine["groups"]]
        first = r'id="ext-benangmerah-g\d+"'

        html = view(anon, special)
        check(
            html.count(CHANCE_NOTE["en"]) == 1
            and above(html, first)
            and "ext-benangmerah-chance-numbers" not in html
            and shown_groups(html) == ids[:50],
            "the result view says once, above the groups, that the proposals look no more alike"
            " than chance, keeps every group in its place, and shows readers no numbers",
        )
        html = view(curator, special)
        check(
            html.count(CHANCE_NOTE["en"]) == 1
            and all(said in html for said in CHANCE_NUMBERS)
            and html.find("ext-benangmerah-chance-numbers") > html.find(CHANCE_NOTE["en"]),
            "a curator also gets the numbers behind the note, in a fold under it",
            next((said for said in CHANCE_NUMBERS if said not in html), ""),
        )
        check(
            CHANCE_NOTE["id"] in view(anon, special, lang="id"),
            "the note speaks Indonesian with uselang=id",
        )
        page = view(anon, CHANCE_RESULT_PAGE)
        check(
            page.count(CHANCE_NOTE["en"]) == 1
            and above(page, "ext-benangmerah-grouptable")
            and "ext-benangmerah-chance-numbers" not in page,
            "the result page says it once, above its table of groups",
        )
        check(
            view(anon, CHANCE_ISSUE_PAGE).count(CHANCE_NOTE["en"]) == 1,
            "the embed says it once, above its priority groups",
        )

        for chance, when in (
            (
                {**CHANCE_CHECK, "at_or_above_floor": 120, "p": 0.0, "unrelated": False},
                "the check found the proposals more alike than chance",
            ),
            ({"available": False, "reason": "no_shares"}, "the check could not run"),
            (None, "the result records no check"),
        ):
            # MediaWiki compares page and parser cache times in whole seconds, so
            # an import in the same second as the last render of the embed could
            # leave that render cached, as for any template. Import a second later.
            time.sleep(1.1)
            load(chance)
            views = {
                "the result view": view(curator, special),
                "the result page": view(anon, CHANCE_RESULT_PAGE),
                "the embed": view(anon, CHANCE_ISSUE_PAGE),
            }
            showing = [
                f"{name}: {html[max(0, at - 200) : at + 200]!r}"
                for name, html in views.items()
                if (at := max(html.find("ext-benangmerah-chance"), html.find(CHANCE_NOTE["en"])))
                >= 0
            ]
            check(not showing, f"no view shows the note when {when}", "; ".join(showing))
    finally:
        # A failure above is the one to report.
        with contextlib.suppress(SystemExit):
            clean_up()


def check_unchecked_duplicates(
    base: str, mw: Path, work: Path, credentials: dict[str, str]
) -> None:
    """When the engine's duplicate check stopped at its limit on work, the
    curators' list of flagged proposals says so above the list: some proposals
    nearly the same as an earlier one may not be flagged. Other readers get no
    such line, and a result whose check compared every proposal has none."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    anon = Session(base)
    special = f"Special:BenangMerah/{UNCHECKED_WIKITHON}"
    engine = latest_revision(anon, SYNTHETIC_RESULT_PAGE)["data"]

    def view(session: Session, lang: str = "en") -> str:
        status, _, html = session.get("index.php", title=special, uselang=lang)
        if status != 200:
            raise SystemExit(f"FAILED: {special} answered {status}")
        return html

    def load(unchecked: int | None) -> None:
        """Import the copy with ``unchecked`` in its summary, or without the count."""
        data = json.loads(json.dumps(engine))
        data["wikithon"]["id"] = UNCHECKED_WIKITHON
        # No curator decisions, so that each import replaces the one before.
        data.pop("curation", None)
        for entry in data["groups"]:
            entry["curation"] = {"status": "auto"}
        data["summary"].pop("responses_unchecked_for_duplicates", None)
        if unchecked is not None:
            data["summary"]["responses_unchecked_for_duplicates"] = unchecked
        imported = import_data(mw, work, data)
        if imported.returncode != 0:
            said = (imported.stdout + imported.stderr)[-500:]
            raise SystemExit(f"FAILED: importClusters.php refused the copy: {said}")
        summary = latest_revision(admin, UNCHECKED_RESULT_PAGE)["data"]["summary"]
        check(
            summary.get("responses_unchecked_for_duplicates") == unchecked,
            "the result page holds the copy "
            + ("without the count" if unchecked is None else f"with {unchecked} unchecked"),
            f"it holds {summary}; the import said: {(imported.stdout + imported.stderr)[-500:]}",
        )

    delete_pages(admin, UNCHECKED_RESULT_PAGE)
    try:
        load(5)
        html = view(curator)
        heading, note = html.find('id="ext-benangmerah-flags"'), html.find(UNCHECKED_NOTE["en"])
        # The flagged proposals this curator may see, or the line that says there are none.
        listed = min(
            (
                at
                for at in (
                    html.find('class="wikitable ext-benangmerah-flags"'),
                    html.find("No proposal was flagged."),
                )
                if at >= 0
            ),
            default=-1,
        )
        check(
            html.count(UNCHECKED_NOTE["en"]) == 1 and 0 <= heading < note < listed,
            "a curator reads, once and above the flagged proposals, that the duplicate check"
            " stopped at its limit on work",
            f"heading at {heading}, note at {note}, list at {listed}",
        )
        check(
            UNCHECKED_NOTE["id"] in view(curator, "id"),
            "the note on the duplicate check speaks Indonesian with uselang=id",
        )
        check(
            UNCHECKED_NOTE["en"] not in view(anon),
            "a reader who is not a curator does not get the note on the duplicate check",
        )
        load(None)
        check(
            UNCHECKED_NOTE["en"] not in view(curator),
            "a new import of a result whose check compared every proposal takes the note away",
        )
    finally:
        # A failure above is the one to report.
        with contextlib.suppress(SystemExit):
            delete_pages(admin, UNCHECKED_RESULT_PAGE)


def import_data(mw: Path, work: Path, data: dict, *args: str) -> subprocess.CompletedProcess:
    """importClusters.php with a result, which may fail."""
    path = work / "smoke.clusters.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    try:
        return subprocess.run(
            ["php", "maintenance/run.php", "BenangMerah:importClusters", *args, str(path)],
            cwd=mw,
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        path.unlink()


def error_codes(answer: dict) -> list[str]:
    return [str(error.get("code")) for error in answer.get("errors", [])]


def delete_pages(admin: Session, *titles: str) -> None:
    """Delete pages that a check made, where they are."""
    for title in titles:
        answer = admin.api(
            action="delete", title=title, reason="Smoke test: clean up", token=admin.token()
        )
        if "delete" not in answer and "missingtitle" not in error_codes(answer):
            raise SystemExit(f"FAILED: could not delete {title}: {answer}")


def made_for(root: Path, wikithon: str) -> dict:
    """The example result, made over for another Wikithon."""
    data = json.loads((root / "docs/examples/clusters.json").read_text(encoding="utf-8"))
    data["wikithon"]["id"] = wikithon
    return data


def check_unreadable_pages(
    base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str]
) -> None:
    """A result page that an XML import filled with something the wiki cannot
    read is listed, shown and embedded with what is wrong; no curator action
    works on it, and importClusters.php replaces it only with --force."""
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    anon = Session(base)
    delete_pages(admin, BROKEN_RESULT_PAGE, NEWER_RESULT_PAGE)

    broken = made_for(root, BROKEN_WIKITHON)
    broken["summary"]["responses_total"] = "three"
    newer = made_for(root, NEWER_WIKITHON)
    newer["schema_version"] = "2.0"
    dump = work / "smoke-unreadable.xml"
    dump.write_text(
        result_dump(
            [(BROKEN_RESULT_PAGE, broken), (NEWER_RESULT_PAGE, newer)],
            "Smoke test: results this wiki cannot read",
        ),
        encoding="utf-8",
    )
    run_maintenance(mw, "importDump", "--username-prefix=smoke", str(dump))
    dump.unlink()
    try:
        says = {
            BROKEN_WIKITHON: "does not fit the clusters schema at",
            NEWER_WIKITHON: "is in format version 2.0, and this version of Benang Merah "
            "reads only 1.0, 1.1",
        }
        status, _, html = anon.get("index.php", title="Special:BenangMerah", uselang="en")
        rows = re.findall(r"<tr\b.*?</tr>", html, re.S)
        check(
            status == 200
            and all(
                any(
                    "ext-benangmerah-list-unreadable" in row
                    and names(row, wikithon)
                    and "does not hold a result that this wiki can read" in row
                    for row in rows
                )
                for wikithon in says
            )
            and any(names(row, EXAMPLE) and "list-unreadable" not in row for row in rows),
            "the list of results names each page it cannot read, says so, and lists the others",
        )
        for wikithon, said in says.items():
            title = f"BenangMerah:{wikithon}"
            status, _, html = anon.get(
                "index.php", title=f"Special:BenangMerah/{wikithon}", uselang="en"
            )
            check(
                status == 200
                and "ext-benangmerah-unreadable" in html
                and said in unescape(html)
                and "undo the edit that changed it" in html,
                f"Special:BenangMerah says why it cannot show {wikithon}",
                content_of(html)[:300],
            )
            status, _, html = anon.get("index.php", title=title, uselang="en")
            check(
                status == 200
                and "ext-benangmerah-unreadable" in html
                and said in unescape(html)
                and "its JSON is shown as it is" in html,
                f"the page {title} shows its JSON and says why it holds no result",
                content_of(html)[:300],
            )
            answer = anon.api(
                action="parse",
                title="Smoke test embed",
                text=f"{{{{#benangmerah:{wikithon}}}}}",
                contentmodel="wikitext",
                prop="text",
                disablelimitreport="1",
            )
            embed = answer["parse"]["text"]
            check(
                "cannot be read, so it is not shown here" in embed
                and f"Special:BenangMerah/{wikithon}" in unescape(urllib.parse.unquote(embed)),
                f"an embed of {wikithon} says it cannot be read, and links to why",
                embed[:300],
            )
            before = page_info(curator, title)[0]["lastrevid"]
            answer = curator.api(
                action="benangmerah",
                wikithon=wikithon,
                op="confirm",
                group="g1",
                token=curator.token(),
            )
            codes = error_codes(answer)
            check(
                any(code.startswith("benangmerah-validation-") for code in codes)
                and page_info(curator, title)[0]["lastrevid"] == before,
                f"a curator action on {wikithon} saves nothing, and says why",
                ", ".join(codes),
            )

        before = page_info(curator, BROKEN_RESULT_PAGE)[0]["lastrevid"]
        done = import_data(mw, work, made_for(root, BROKEN_WIKITHON))
        said = done.stdout + done.stderr
        check(
            done.returncode != 0
            and "does not hold a grouping result that this wiki can read" in said
            and says[BROKEN_WIKITHON] in said
            and "--force" in said
            and page_info(curator, BROKEN_RESULT_PAGE)[0]["lastrevid"] == before,
            "importClusters.php does not replace a page it cannot read, and says why",
            said[-400:],
        )
        done = import_data(mw, work, made_for(root, BROKEN_WIKITHON), "--force")
        _, _, html = anon.get(
            "index.php", title=f"Special:BenangMerah/{BROKEN_WIKITHON}", uselang="en"
        )
        check(
            done.returncode == 0
            and latest_revision(curator, BROKEN_RESULT_PAGE)["data"]["summary"]["responses_total"]
            == 3
            and "ext-benangmerah-unreadable" not in html
            and 'id="ext-benangmerah-groups"' in html,
            "with --force it does, and the result shows again",
            (done.stdout + done.stderr)[-400:],
        )
    finally:
        delete_pages(admin, BROKEN_RESULT_PAGE, NEWER_RESULT_PAGE)


def check_moves(base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str]) -> None:
    """A result page cannot be moved, except to the title its result names."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    anon = Session(base)
    target = f"BenangMerah:{MISPLACED_WIKITHON}"
    delete_pages(admin, MISPLACED_RESULT_PAGE, target)

    before = page_info(admin, RESULT_PAGE)[0]["lastrevid"]
    answer = admin.api(
        action="move",
        to=f"{RESULT_PAGE}_moved",
        reason="Smoke test: move a result page",
        noredirect="1",
        token=admin.token(),
        **{"from": RESULT_PAGE},
    )
    moved, stayed = page_info(admin, f"{RESULT_PAGE}_moved", RESULT_PAGE)
    check(
        "benangmerah-move-refused" in error_codes(answer)
        and "missing" in moved
        and stayed.get("lastrevid") == before,
        "a result page cannot be moved away from its Wikithon's name, and the move says why",
        json.dumps(answer)[:300],
    )

    # A result that came in under another title, which a move puts right.
    dump = work / "smoke-misplaced.xml"
    dump.write_text(
        result_dump(
            [(MISPLACED_RESULT_PAGE, made_for(root, MISPLACED_WIKITHON))],
            "Smoke test: a result under another title",
        ),
        encoding="utf-8",
    )
    run_maintenance(mw, "importDump", "--username-prefix=smoke", str(dump))
    dump.unlink()
    try:
        wrong = MISPLACED_RESULT_PAGE.split(":", 1)[1]
        status, _, html = anon.get("index.php", title=f"Special:BenangMerah/{wrong}", uselang="en")
        check(
            status == 200
            and "ext-benangmerah-unreadable" in html
            and f'but the result is for "{MISPLACED_WIKITHON}"' in unescape(html),
            "a result under the title of another Wikithon is not shown there, and says why",
            content_of(html)[:300],
        )
        answer = admin.api(
            action="move",
            to=target,
            reason="Smoke test: put a result where it belongs",
            noredirect="1",
            token=admin.token(),
            **{"from": MISPLACED_RESULT_PAGE},
        )
        status, _, html = anon.get(
            "index.php", title=f"Special:BenangMerah/{MISPLACED_WIKITHON}", uselang="en"
        )
        check(
            "move" in answer
            and status == 200
            and "ext-benangmerah-unreadable" not in html
            and 'id="ext-benangmerah-groups"' in html,
            "it can be moved to the title its result names, and shows there",
            json.dumps(answer)[:300],
        )
    finally:
        delete_pages(admin, MISPLACED_RESULT_PAGE, target)


def check_two_curators(base: str, mw: Path, work: Path, credentials: dict[str, str]) -> None:
    """Two curators who opened a result at the same revision: the second is
    refused only for a group the first changed, and keeps what was typed. A
    note must be given, and an empty one removes it."""
    first = Session(base)
    first.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    second = Session(base)
    second.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    engine = json.loads((work / "synthetic.clusters.json").read_text(encoding="utf-8"))
    engine["wikithon"]["id"] = CURATORS_WIKITHON
    done = import_data(mw, work, engine, "--force")
    if done.returncode != 0:
        raise SystemExit(f"FAILED: could not import {CURATORS_RESULT_PAGE}: {done.stderr}")
    try:
        path = f"Special:BenangMerah/{CURATORS_WIKITHON}"
        _, _, seen_first = first.get("index.php", title=path, uselang="en")
        _, _, seen_second = second.get("index.php", title=path, uselang="en")
        one, other = (entry["id"] for entry in engine["groups"][:2])
        forms = {
            (seen, group_id): form_for(html, "note", group_id)
            for seen, html in (("first", seen_first), ("second", seen_second))
            for group_id in (one, other)
        }
        check(all(forms.values()), f"both curators see the note forms of {one} and {other}")

        status, url, _ = submit(
            first, base, forms["first", one], **{"bm-note": "Smoke test note one"}
        )
        check(status == 200 and "bm-saved=" in url, f"the first curator's note on {one} is saved")
        status, url, _ = submit(
            second, base, forms["second", other], **{"bm-note": "Smoke test note two"}
        )
        both = latest_revision(admin, CURATORS_RESULT_PAGE)
        check(
            status == 200
            and "bm-saved=" in url
            and group(both, one)["curation"].get("note") == "Smoke test note one"
            and group(both, other)["curation"].get("note") == "Smoke test note two",
            f"the second curator's note on {other}, from the same revision, is saved too, "
            "and the first one's stays",
        )
        status, url, html = submit(
            second, base, forms["second", one], **{"bm-note": "Smoke test note three"}
        )
        check(
            status == 200
            and "bm-saved=" not in url
            and f"Someone else changed group {one} while you were looking" in html
            and "Smoke test note three</textarea>" in html
            and latest_revision(admin, CURATORS_RESULT_PAGE)["revid"] == both["revid"],
            f"a note on {one}, which the first curator changed, is refused as a conflict, "
            "and what was typed stays in the form",
            content_of(html)[:300],
        )

        answer = first.api(
            action="benangmerah",
            wikithon=CURATORS_WIKITHON,
            op="note",
            group=one,
            token=first.token(),
        )
        check(
            "nonote" in error_codes(answer)
            and latest_revision(admin, CURATORS_RESULT_PAGE)["revid"] == both["revid"],
            "the API refuses op=note without a note, instead of removing the note",
            json.dumps(answer)[:300],
        )
        answer = first.api(
            action="benangmerah",
            wikithon=CURATORS_WIKITHON,
            op="note",
            group=one,
            note="",
            token=first.token(),
        )
        cleared = latest_revision(admin, CURATORS_RESULT_PAGE)
        check(
            answer.get("benangmerah", {}).get("result") == "Success"
            and "note" not in group(cleared, one).get("curation", {})
            and group(cleared, other)["curation"].get("note") == "Smoke test note two",
            "an empty note removes the note",
            json.dumps(answer)[:300],
        )
    finally:
        delete_pages(admin, CURATORS_RESULT_PAGE)


def check_regrouping(base: str, mw: Path, work: Path, credentials: dict[str, str]) -> None:
    """Curators move proposals between groups, out of them and into them, and
    make a new group of some, through the API: each move is an edit with its
    own summary, a move only conflicts with a change to a group it acts on, a
    withdrawn proposal is not moved, and undo takes a move back."""
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    engine = json.loads((work / "synthetic.clusters.json").read_text(encoding="utf-8"))
    data = json.loads(json.dumps(engine))
    data["wikithon"]["id"] = REGROUP_WIKITHON
    # A unique voice whose page does not exist, so it counts as withdrawn.
    data["unique"].append({"response_id": REGROUP_MISSING, "lang": "id"})
    data["summary"]["responses_unique"] += 1
    data["summary"]["responses_total"] += 1
    data["summary"]["languages"]["id"] = data["summary"]["languages"].get("id", 0) + 1
    done = import_data(mw, work, data)
    if done.returncode != 0:
        raise SystemExit(f"FAILED: could not import {REGROUP_RESULT_PAGE}: {done.stderr}")

    def move(
        group_id: str, proposals: list[str], into: str | None = None, base_revision: int = 0
    ) -> dict:
        extra = {"into": into} if into is not None else {}
        return curator.api(
            action="benangmerah",
            wikithon=REGROUP_WIKITHON,
            op="move" if into is not None else "split",
            group=group_id,
            proposals="|".join(proposals),
            baserevid=str(base_revision),
            token=curator.token(),
            **extra,
        )

    def ids(revision: dict) -> list[str]:
        return [entry["id"] for entry in revision["data"]["groups"]]

    try:
        start = latest_revision(curator, REGROUP_RESULT_PAGE)
        groups = start["data"]["groups"]
        check(
            all(set(entry.get("member_details", {})) == set(entry["members"]) for entry in groups)
            and any("closest_group" in voice for voice in start["data"]["unique"]),
            "the engine's result on the wiki gives each member's language and similarity, "
            "and the closest group of unique voices",
        )
        pairs = [entry["id"] for entry in groups if entry["size"] == 2]
        larger = [entry["id"] for entry in groups if entry["size"] >= 3]
        one, other, third, fourth = larger[0], pairs[0], pairs[1], pairs[2]
        moved = group(start, one)["members"][-1]

        answer = move(one, [moved], other, start["revid"])
        after = latest_revision(curator, REGROUP_RESULT_PAGE)
        check(
            answer.get("benangmerah", {}).get("result") == "Success"
            and after["comment"]
            == f"Benang Merah: moved 1 proposal from group {one} to group {other}"
            and "benangmerah-curation" in after["tags"]
            and moved in group(after, other)["members"]
            and moved not in group(after, one)["members"]
            and "similarity" not in group(after, other)["member_details"][moved],
            f"a proposal moves from {one} to {other} as one tagged edit, without a similarity "
            "the engine never measured",
            json.dumps(answer)[:300],
        )

        answer = move(one, [group(start, one)["members"][0]], third, start["revid"])
        check(
            "benangmerah-error-conflict" in error_codes(answer)
            and latest_revision(curator, REGROUP_RESULT_PAGE)["revid"] == after["revid"],
            f"a move from {one}, which changed since the revision seen, is refused as a conflict",
            json.dumps(answer)[:300],
        )
        answer = move(third, [group(start, third)["members"][0]], fourth, start["revid"])
        kept = latest_revision(curator, REGROUP_RESULT_PAGE)
        check(
            answer.get("benangmerah", {}).get("result") == "Success"
            and third not in ids(kept)
            and moved in group(kept, other)["members"]
            and kept["comment"].startswith(
                f"Benang Merah: moved 1 proposal from group {third} to group {fourth}; "
                f"group {third} had one proposal left"
            ),
            f"a move between {third} and {fourth}, from the same revision, is saved and keeps the "
            f"first; {third}, left with one proposal, is removed and says so",
            kept["comment"],
        )

        voices = [
            voice["response_id"]
            for voice in kept["data"]["unique"]
            if voice["response_id"] != REGROUP_MISSING
        ][:3]
        answer = move("unique", voices, one)
        joined = latest_revision(curator, REGROUP_RESULT_PAGE)
        check(
            answer.get("benangmerah", {}).get("result") == "Success"
            and joined["comment"]
            == f"Benang Merah: moved 3 proposals from the unique voices to group {one}"
            and set(voices) <= set(group(joined, one)["members"])
            and joined["data"]["summary"]["responses_unique"]
            == kept["data"]["summary"]["responses_unique"] - 3,
            f"three unique voices move into {one} at once",
            json.dumps(answer)[:300],
        )

        answer = move("unique", [REGROUP_MISSING], one)
        check(
            "benangmerah-error-move-withdrawn" in error_codes(answer)
            and REGROUP_MISSING not in json.dumps(answer)
            and latest_revision(curator, REGROUP_RESULT_PAGE)["revid"] == joined["revid"],
            "a withdrawn proposal is not moved, and the error does not name it",
            json.dumps(answer)[:300],
        )
        answer = move(one, [voices[0]], "unique")
        out = latest_revision(curator, REGROUP_RESULT_PAGE)
        check(
            answer.get("benangmerah", {}).get("result") == "Success"
            and out["comment"]
            == f"Benang Merah: moved 1 proposal from group {one} to the unique voices"
            and voices[0] in [voice["response_id"] for voice in out["data"]["unique"]],
            "a proposal moves out of every group, back to the unique voices",
            json.dumps(answer)[:300],
        )

        chosen = group(out, one)["members"][:2]
        answer = move(one, chosen)
        split = latest_revision(curator, REGROUP_RESULT_PAGE)
        new_id = ids(split)[ids(split).index(one) + 1]
        check(
            answer.get("benangmerah", {}).get("result") == "Success"
            and split["comment"]
            == f"Benang Merah: made a new group, {new_id}, of 2 proposals from group {one}"
            and new_id not in ids(out)
            and group(split, new_id)["members"] == chosen
            and not set(chosen) & set(group(split, one)["members"]),
            f"two proposals of {one} make a new group, {new_id}, right after it",
            json.dumps(answer)[:300],
        )
        status, _, html = curator.get(
            "index.php", title=f"Special:BenangMerah/{REGROUP_WIKITHON}", uselang="en"
        )
        check(
            status == 200 and f'id="ext-benangmerah-{new_id}"' in html,
            f"the view shows the new group {new_id}",
        )

        answer = curator.api(
            action="edit",
            title=REGROUP_RESULT_PAGE,
            undo=str(split["revid"]),
            token=curator.token(),
        )
        undone = latest_revision(curator, REGROUP_RESULT_PAGE)
        check(
            answer.get("edit", {}).get("result") == "Success"
            and ids(undone) == ids(out)
            and group(undone, one)["members"] == group(out, one)["members"],
            "undo takes the split back, like any edit",
            json.dumps(answer)[:300],
        )
        check_regrouping_forms(base, curator, one, other, undone)
        before = latest_revision(curator, REGROUP_RESULT_PAGE)
        again = import_data(mw, work, data)
        after = latest_revision(curator, REGROUP_RESULT_PAGE)
        moved = after["data"].get("curation", {}).get("moved", {})
        check(
            again.returncode == 0
            and moved
            and moved == before["data"].get("curation", {}).get("moved", {})
            and all(places(after).get(rid) == place for rid, place in moved.items()),
            "a new import keeps the proposals curators moved where they put them",
            (again.stderr + again.stdout)[-300:],
        )
    finally:
        delete_pages(admin, REGROUP_RESULT_PAGE)


def lang_of(data: dict, rid: str) -> str:
    """A proposal's language, as an engine result gives it."""
    for entry in data["groups"]:
        if rid in entry.get("member_details", {}):
            return entry["member_details"][rid]["lang"]
    return next(v["lang"] for v in data["unique"] if v["response_id"] == rid)


def tally(entry: dict, lang: str, by: int) -> None:
    entry["languages"][lang] = entry["languages"].get(lang, 0) + by
    if entry["languages"][lang] <= 0:
        del entry["languages"][lang]


def without_proposal(data: dict, rid: str) -> None:
    """Take a proposal out of an engine result, as when its consent is
    withdrawn before the export."""
    lang = lang_of(data, rid)
    for entry in data["groups"]:
        if rid in entry["members"]:
            entry["members"].remove(rid)
            entry["size"] -= 1
            entry["member_details"].pop(rid, None)
            quotes = [e for e in entry["representatives"] if e["response_id"] != rid]
            first = entry["members"][0]
            entry["representatives"] = quotes or [
                {"response_id": first, "lang": entry["member_details"][first]["lang"]}
            ]
            tally(entry, lang, -1)
            entry.pop("cohesion", None)
            entry.pop("borderline", None)
            data["summary"]["responses_grouped"] -= 1
    if any(v["response_id"] == rid for v in data["unique"]):
        data["unique"] = [v for v in data["unique"] if v["response_id"] != rid]
        data["summary"]["responses_unique"] -= 1
    data["summary"]["responses_total"] -= 1
    data["summary"]["languages"][lang] -= 1
    neighbours = data.get("neighbours", {})
    neighbours.pop(rid, None)
    for key in neighbours:
        neighbours[key] = [n for n in neighbours[key] if n["response_id"] != rid]
    data.get("glosses", {}).pop(rid, None)
    data.get("revisions", {}).pop(rid, None)


def held_up(
    mw: Path, work: Path, where: str, meanwhile: Callable[[], None], *args: str, typed: str = ""
) -> subprocess.CompletedProcess:
    """A script of the wiki, held up on its way to saving a page while something
    else happens (see BENANG_MERAH_DEV_HOLD in LocalSettings.dev.php)."""
    held = work / HELD_FILE
    with concurrent.futures.ThreadPoolExecutor() as pool:
        script = pool.submit(
            subprocess.run,
            ["php", "maintenance/run.php", *args],
            cwd=mw,
            env={**os.environ, "BENANG_MERAH_DEV_HOLD": where},
            input=typed,
            capture_output=True,
            text=True,
            check=False,
        )
        try:
            while not held.exists() and not script.done():
                time.sleep(0.05)
            meanwhile()
        finally:
            held.unlink(missing_ok=True)
        return script.result()


def check_saved_meanwhile(base: str, mw: Path, work: Path, credentials: dict[str, str]) -> None:
    """What a curator saves after an import, or another curator's action, has
    read the result page is never overwritten, whether it comes before Benang
    Merah checks that the page is still the one that was read, or between that
    check and MediaWiki's own. Whoever comes late saves nothing and says so, and
    the same import, run again, carries everything over. The late import and the
    late action are processes of their own, held up at that very moment; the
    action goes through the service that the form and the API use. The first
    import has read a page without any curation, which it would replace."""
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    engine = json.loads((work / "synthetic.clusters.json").read_text(encoding="utf-8"))
    engine["wikithon"]["id"] = MEANWHILE_WIKITHON
    done = import_data(mw, work, engine)
    if done.returncode != 0:
        raise SystemExit(f"FAILED: could not import {MEANWHILE_RESULT_PAGE}: {done.stderr}")
    engine["generated_at"] = made_now()
    path = work / "smoke.meanwhile.json"
    path.write_text(json.dumps(engine, ensure_ascii=False), encoding="utf-8")
    late_note = "\n".join(
        [
            "$bmServices = MediaWiki\\MediaWikiServices::getInstance()",
            "$bmStatus = $bmServices->get( 'BenangMerah.CurationService' )->apply("
            f" $bmServices->getUserFactory()->newFromName( '{credentials['CURATOR_USER']}' ),"
            f" $bmServices->getTitleFactory()->newFromText( '{MEANWHILE_RESULT_PAGE}' ),"
            " 'note', '%s', [ 'note' => 'Smoke test: too late' ] )",
            "echo $bmStatus->isOK() ? 'Saved' : wfMessage( $bmStatus->getMessages()[0] )->text()",
            "",
        ]
    )

    def write_note(group_id: str, note: str) -> None:
        answer = curator.api(
            action="benangmerah",
            wikithon=MEANWHILE_WIKITHON,
            op="note",
            group=group_id,
            note=note,
            token=curator.token(),
        )
        if answer.get("benangmerah", {}).get("result") != "Success":
            raise SystemExit(f"FAILED: could not write a note on {group_id}: {answer}")

    # Who comes late, where they are held up, and what they then say.
    changed = "The result page changed while this was being saved, so nothing was saved"
    turns = [
        ("import", "summary", changed),
        ("action", "summary", changed),
        ("import", "save", "Edit conflict"),
        ("action", "save", "Edit conflict"),
    ]
    notes = {}
    try:
        for entry, (who, where, says) in zip(engine["groups"], turns, strict=False):
            note = f"Smoke test: saved while the {who} waits at its {where}"
            meanwhile = functools.partial(write_note, entry["id"], note)
            if who == "import":
                script = ["BenangMerah:importClusters", str(path)]
                late = held_up(mw, work, where, meanwhile, *script)
            else:
                late = held_up(mw, work, where, meanwhile, "eval", typed=late_note % entry["id"])
            said = late.stdout + late.stderr
            page = latest_revision(admin, MEANWHILE_RESULT_PAGE)
            now = group(page, entry["id"])["curation"].get("note")
            check(
                says in said
                and (who == "action" or late.returncode != 0)
                and "benangmerah-curation" in page["tags"]
                and now == note,
                f"an {who} held up at its {where} saves nothing and says so, "
                "and the note a curator saved meanwhile stays",
                f"the note is {now!r}, the {who} said {said[-400:]!r}",
            )
            notes[entry["id"]] = note
        run_maintenance(mw, "BenangMerah:importClusters", str(path))
        page = latest_revision(admin, MEANWHILE_RESULT_PAGE)
        now = {g["id"]: g["curation"].get("note") for g in page["data"]["groups"]}
        check(
            len(notes) == len(turns)
            and page["data"]["generated_at"] == engine["generated_at"]
            and now == {g["id"]: notes.get(g["id"]) for g in engine["groups"]},
            "the same import, run again, carries over every note saved meanwhile",
            json.dumps(now),
        )
    finally:
        path.unlink()
        delete_pages(admin, MEANWHILE_RESULT_PAGE)


def check_carry_over(base: str, mw: Path, work: Path, credentials: dict[str, str]) -> None:
    """Two rounds with curation between them: the second import keeps the
    curators' work, by the rules of the README. A confirmed group keeps its
    proposals, less one withdrawn, and the one a curator moved in, and gets the
    proposal the engine now puts with them as a suggestion; a rejected group
    stays rejected; a name follows its group; a note whose group the engine
    broke up goes on the list; a proposal new since the first round is marked
    as new. Importing the same file again changes nothing. Then curators act
    on what the import left them: they turn the suggestion down, which the
    next import keeps, and undo that, move it in, give the note on the list to
    a group and take it off the list. Last, --force starts again from the
    engine."""
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    reader = Session(base)
    engine = json.loads((work / "synthetic.clusters.json").read_text(encoding="utf-8"))
    engine["wikithon"]["id"] = CARRY_WIKITHON
    flagged = {flag["response_id"] for flag in engine["flags"]}
    flagged |= {flag.get("duplicate_of") for flag in engine["flags"]}
    # The groups can come out differently on another CPU, so each is chosen by its shape.
    big = next(
        g
        for g in engine["groups"]
        if g["size"] >= 3 and any(m not in flagged for m in g["members"])
    )
    kept = big["id"]
    gone = next(m for m in big["members"] if m not in flagged)
    named, noted, rejected = [g["id"] for g in engine["groups"] if g["id"] != kept][:3]
    voices = [v["response_id"] for v in engine["unique"] if v["response_id"] not in flagged]
    voice, fresh, wanderer = voices[:3]

    first = json.loads(json.dumps(engine))
    without_proposal(first, fresh)
    second = json.loads(json.dumps(engine))
    without_proposal(second, gone)
    # The engine now puts the unique voice wanderer with the proposals of the
    # confirmed group, and finds no group for the proposals of the noted one.
    lang = lang_of(second, wanderer)
    second["unique"] = [v for v in second["unique"] if v["response_id"] != wanderer]
    target = group({"data": second}, kept)
    target["members"].append(wanderer)
    target["size"] += 1
    target["member_details"][wanderer] = {"lang": lang, "similarity": 0.3}
    tally(target, lang, 1)
    broken = group({"data": second}, noted)
    second["groups"].remove(broken)
    for rid in broken["members"]:
        second["unique"].append({"response_id": rid, "lang": broken["member_details"][rid]["lang"]})
    for v in second["unique"]:
        if v.get("closest_group", {}).get("id") == noted:
            del v["closest_group"]
    second["summary"]["responses_grouped"] += 1 - len(broken["members"])
    second["summary"]["responses_unique"] += len(broken["members"]) - 1

    done = import_data(mw, work, first)
    if done.returncode != 0:
        raise SystemExit(f"FAILED: could not import {CARRY_RESULT_PAGE}: {done.stderr}")

    def act(op: str, group_id: str, **params: str) -> dict:
        return curator.api(
            action="benangmerah",
            wikithon=CARRY_WIKITHON,
            op=op,
            group=group_id,
            token=curator.token(),
            **params,
        )

    try:
        answers = [
            act("confirm", kept),
            act("rename", named, lang="id", label=CARRY_LABEL),
            act("note", noted, note=CARRY_NOTE),
            act("reject", rejected),
            act("move", "unique", proposals=voice, into=kept),
        ]
        check(
            all(a.get("benangmerah", {}).get("result") == "Success" for a in answers),
            "between two rounds, curators confirm, name, note and reject groups, "
            "and move a proposal",
            json.dumps(answers)[:300],
        )
        curated = latest_revision(curator, CARRY_RESULT_PAGE)
        done = import_data(mw, work, second)
        carried = latest_revision(curator, CARRY_RESULT_PAGE)
        data = carried["data"]
        where = places(carried)
        mine = set(group(curated, kept)["members"]) - {gone}
        listed = data.get("curation", {}).get("uncarried", [])
        check(
            done.returncode == 0
            and "the import carried over the curators' work" in done.stdout
            and set(group(carried, kept)["members"]) == mine
            and voice in mine
            and status_of(group(carried, kept)) == "confirmed"
            and group(carried, kept)["curation"].get("suggested") == [wanderer]
            and where.get(wanderer) == "unique"
            and status_of(group(carried, rejected)) == "rejected"
            and group(carried, rejected)["members"] == group(curated, rejected)["members"]
            and group(carried, named)["label"] == {"text": {"id": CARRY_LABEL}, "source": "curator"}
            and noted not in [g["id"] for g in data["groups"]]
            and listed == [{"group": noted, "note": CARRY_NOTE, "proposals": broken["members"]}]
            and data["curation"].get("new") == [fresh]
            and data["curation"].get("moved") == {voice: kept}
            and gone not in where,
            "the second round keeps the confirmed and the rejected group, the move and the name, "
            "suggests the proposal the engine now puts with the confirmed group, marks the new "
            "proposal, lists the note whose group the engine broke up, and lets go of the "
            "withdrawn proposal",
            (done.stderr + done.stdout)[-400:],
        )
        check(
            "carried over the curators' work: 2 groups kept with their proposals, 1 move, "
            "and the decisions of 1 group"
            in carried["comment"]
            and "to look at: 1 new proposal and 1 suggestion for kept groups" in carried["comment"]
            and f"the decisions of group {noted}, which no group took over, are on the list "
            "for curators"
            in carried["comment"]
            and "1 proposal no longer in the result left its place" in carried["comment"],
            "the import's edit summary says what was carried over and what needs a look",
            carried["comment"],
        )
        special = f"Special:BenangMerah/{CARRY_WIKITHON}"
        _, _, members = curator.get(
            "index.php", title=special, uselang="en", **{"bm-members": kept}
        )
        _, _, view = curator.get("index.php", title=special, uselang="en")
        _, _, unique = curator.get(
            "index.php", title=special, uselang="en", **{"bm-members": "unique"}
        )
        _, _, public = reader.get("index.php", title=special, uselang="en")
        check(
            'id="ext-benangmerah-suggested"' in members
            and "now among the " in members
            and "1 proposal is suggested for group " in view
            and 'id="ext-benangmerah-uncarried"' in view
            and f"Group {noted}" in view
            and CARRY_NOTE in view
            and '<strong class="ext-benangmerah-new">new</strong>' in unique
            and "ext-benangmerah-uncarried" not in public
            and "ext-benangmerah-new" not in public,
            "curators see the suggestion, the decisions to look at and the new proposal; "
            "readers see none of them",
        )
        again = import_data(mw, work, second)
        check(
            again.returncode == 0
            and "nothing to do" in again.stdout
            and latest_revision(curator, CARRY_RESULT_PAGE)["revid"] == carried["revid"],
            "importing the same file again changes nothing",
            (again.stderr + again.stdout)[-300:],
        )
        check_carried_actions(
            base, curator, reader, act, mw, work, second, carried["revid"], (kept, named, noted)
        )
        forced = import_data(mw, work, second, "--force")
        fresh_start = latest_revision(curator, CARRY_RESULT_PAGE)
        check(
            forced.returncode == 0
            and "curation" not in fresh_start["data"]
            and status_of(group(fresh_start, kept)) == "auto"
            and noted not in [g["id"] for g in fresh_start["data"]["groups"]],
            "--force starts again from the engine's result",
            (forced.stderr + forced.stdout)[-300:],
        )
    finally:
        delete_pages(admin, CARRY_RESULT_PAGE)


def check_carried_actions(
    base: str,
    curator: Session,
    reader: Session,
    act: Callable[..., dict],
    mw: Path,
    work: Path,
    second: dict,
    carried: int,
    ids: tuple[str, str, str],
) -> None:
    """What curators do with what the second import left them, by the rules of
    the README: a suggestion turned down through the form stays turned down at
    the next import, and is on the list of what curators turned down, until the
    decline is taken back, through the form, or undone; one moved in through the
    API stays moved; the decisions on the list go to a group through the form,
    or off the list through the API. Each is an edit with its own summary,
    refused as a conflict only when what it acts on changed, and never for a
    withdrawn proposal, which no count takes in."""
    kept, named, noted = ids
    special = f"Special:BenangMerah/{CARRY_WIKITHON}"
    start = latest_revision(curator, CARRY_RESULT_PAGE)
    wanderer = group(start, kept)["curation"]["suggested"][0]
    listed = start["data"]["curation"]["uncarried"]

    def post(form: dict, pairs: list[tuple[str, str]]) -> tuple[int, str, str]:
        """Post a form with the chosen boxes, which share one name."""
        fields = [
            (name, value) for name, value in form["fields"].items() if name != "bm-proposals[]"
        ]
        action = urllib.parse.urljoin(base + "/", form["attrs"]["action"])
        body = urllib.parse.urlencode(fields + pairs).encode("utf-8")
        return curator._open(urllib.request.Request(action, data=body))

    def latest() -> dict:
        return latest_revision(curator, CARRY_RESULT_PAGE)

    def undo(revid: int) -> dict:
        return curator.api(
            action="edit", title=CARRY_RESULT_PAGE, undo=str(revid), token=curator.token()
        )

    _, _, members = curator.get("index.php", title=special, uselang="en", **{"bm-members": kept})
    _, _, public = reader.get("index.php", title=special, uselang="en", **{"bm-members": kept})
    form = form_for(members, "suggested", kept)
    check(
        start["revid"] == carried
        and form is not None
        and form["fields"].get("bm-proposals[]") == wanderer
        and 'id="bm-suggested-1"' in members
        and {("bm-op", "take"), ("bm-op", "decline")} <= set(form["buttons"])
        and "ext-benangmerah-form--suggested" not in public,
        f"the proposal suggested for {kept} has a box, and buttons that move it in or turn it "
        "down, for curators only",
    )
    if form is None:
        return
    status, url, html = post(form, [("bm-op", "decline")])
    check(
        status == 200
        and "bm-saved=" not in url
        and "Choose the suggested proposals." in html
        and latest()["revid"] == carried,
        "turning down a suggestion without choosing one saves nothing, and says why",
        content_of(html)[:300],
    )
    status, url, html = post(form, [("bm-proposals[]", wanderer), ("bm-op", "decline")])
    declined = latest()
    summary = f"Benang Merah: turned down 1 suggested proposal for group {kept}"
    check(
        status == 200
        and "bm-saved=" in url
        and f"bm-members={kept}" in url
        and summary in html
        and declined["comment"] == summary
        and "benangmerah-curation" in declined["tags"]
        and "suggested" not in group(declined, kept)["curation"]
        and group(declined, kept)["curation"].get("declined") == [wanderer]
        and places(declined).get(wanderer) == "unique"
        and 'id="ext-benangmerah-suggested"' not in html,
        "a curator turns the suggestion down through the form, as an edit with its summary, "
        "and the proposal stays where it is",
        declined["comment"],
    )
    repeat = import_data(mw, work, second)
    check(
        repeat.returncode == 0
        and "nothing to do" in repeat.stdout
        and latest()["revid"] == declined["revid"],
        "the next import does not suggest the proposal turned down again",
        (repeat.stderr + repeat.stdout)[-300:],
    )
    check_declined_list(base, curator, reader, act, mw, work, second, kept, wanderer, post)
    answer = undo(declined["revid"])
    undone = latest()
    check(
        answer.get("edit", {}).get("result") == "Success"
        and group(undone, kept)["curation"].get("suggested") == [wanderer]
        and "declined" not in group(undone, kept)["curation"],
        "undo brings the suggestion back",
        json.dumps(answer)[:300],
    )

    # A suggested proposal without a page is withdrawn, and so is one turned down:
    # no view lists or counts them, and no action moves the first in, turns it
    # down, or takes back turning the second down.
    _, _, before = curator.get("index.php", title=special, uselang="en")
    missing = "WikithonResponse:Smoke_test_carry_withdrawn"
    gone_too = "WikithonResponse:Smoke_test_carry_withdrawn_declined"
    data = json.loads(json.dumps(undone["data"]))
    for response_id in (missing, gone_too):
        data["unique"].append({"response_id": response_id, "lang": "id"})
        data["summary"]["responses_total"] += 1
        data["summary"]["responses_unique"] += 1
        data["summary"]["languages"]["id"] = data["summary"]["languages"].get("id", 0) + 1
    group({"data": data}, kept)["curation"]["suggested"].append(missing)
    group({"data": data}, kept)["curation"]["declined"] = [gone_too]
    edit = curator.api(
        action="edit",
        title=CARRY_RESULT_PAGE,
        text=json.dumps(data, ensure_ascii=False),
        summary="Smoke test: suggest a proposal without a page, and turn down another",
        token=curator.token(),
    )
    edited = edit.get("edit", {}).get("newrevid")
    answers = [
        act("take", kept, proposals=missing),
        act("decline", kept, proposals=missing),
        act("undecline", kept, proposals=gone_too),
    ]
    _, _, members = curator.get("index.php", title=special, uselang="en", **{"bm-members": kept})
    _, _, view = curator.get("index.php", title=special, uselang="en")
    check(
        edit.get("edit", {}).get("result") == "Success"
        and "benangmerah-error-move-withdrawn" in error_codes(answers[0])
        and "benangmerah-error-decline-withdrawn" in error_codes(answers[1])
        and "benangmerah-error-undecline-withdrawn" in error_codes(answers[2])
        and missing not in json.dumps(answers)
        and gone_too not in json.dumps(answers)
        and missing not in members
        and gone_too not in members
        and 'id="ext-benangmerah-declined"' not in members
        and latest()["revid"] == edited,
        "a withdrawn proposal is neither listed as suggested or turned down, moved in, turned "
        "down nor taken back, and the errors do not name it",
        json.dumps([edit, *answers])[:300],
    )
    check(
        f"1 proposal is suggested for group {kept} since the last import" in view
        and f"turned down for group {kept}" not in view
        and stats(view) == stats(before),
        "the link to the suggestions counts only the one that may be shown, there is no link"
        " to what was turned down, and the summary counts neither withdrawn proposal",
        json.dumps([stats(before), stats(view)]),
    )
    undo(int(edited or 0))

    taken = act("take", kept, proposals=wanderer)
    took = latest()
    summary = f"Benang Merah: moved 1 suggested proposal into group {kept}"
    check(
        taken.get("benangmerah", {}).get("result") == "Success"
        and took["comment"] == summary
        and places(took).get(wanderer) == kept
        and took["data"]["curation"]["moved"].get(wanderer) == kept
        and "suggested" not in group(took, kept)["curation"],
        "through the API, a curator moves the suggestion in, and the record of moves keeps it "
        "there for the next import",
        json.dumps(taken)[:300],
    )

    _, _, view = curator.get("index.php", title=special, uselang="en")
    form = form_for(view, "give", noted)
    menu = form["menus"].get("bm-into", []) if form else []
    check(
        form is not None
        and menu[:1] == [""]
        and {kept, named} <= set(menu)
        and {("bm-op", "give"), ("bm-op", "dismiss")} <= set(form["buttons"]),
        f"the decisions listed for {noted} have a menu of groups that starts empty, and "
        "buttons that give them to the group chosen or take them off the list",
    )
    if form is None:
        return
    status, url, html = submit(curator, base, form, **{"bm-into": "", "bm-op": "give"})
    check(
        status == 200
        and "bm-saved=" not in url
        and f"Choose the group to give the decisions of group {noted} to." in html
        and latest()["revid"] == took["revid"],
        "giving the decisions without choosing a group saves nothing, and says why",
        content_of(html)[:300],
    )
    status, url, html = submit(curator, base, form, **{"bm-into": named, "bm-op": "give"})
    given = latest()
    summary = f"Benang Merah: gave the decisions listed for group {noted} to group {named}"
    check(
        status == 200
        and "bm-saved=" in url
        and f"bm-group={named}" in url
        and summary in html
        and given["comment"] == summary
        and "benangmerah-curation" in given["tags"]
        and group(given, named)["curation"].get("note") == CARRY_NOTE
        and group(given, named)["label"] == group(took, named)["label"]
        and "uncarried" not in given["data"].get("curation", {}),
        f"a curator gives the note on the list to {named} through the form, which keeps its "
        "own name, and the list is empty",
        given["comment"],
    )
    status, url, html = submit(curator, base, form, **{"bm-into": kept, "bm-op": "give"})
    answer = act("dismiss", noted)
    check(
        status == 200
        and "bm-saved=" not in url
        and "Someone else changed" in html
        and "benangmerah-error-noentry" in error_codes(answer)
        and latest()["revid"] == given["revid"],
        "giving the same decisions again from the revision seen before is refused as a "
        "conflict, and taking them off a list that no longer has them is refused",
        content_of(html)[:300],
    )
    answer = undo(given["revid"])
    back = latest()
    check(
        answer.get("edit", {}).get("result") == "Success"
        and back["data"]["curation"].get("uncarried") == listed
        and "note" not in group(back, named)["curation"],
        "undo puts the decisions back on the list, and takes the note off the group",
        json.dumps(answer)[:300],
    )
    dismissed = act("dismiss", noted)
    off = latest()
    summary = f"Benang Merah: took the decisions listed for group {noted} off the list"
    check(
        dismissed.get("benangmerah", {}).get("result") == "Success"
        and off["comment"] == summary
        and "uncarried" not in off["data"].get("curation", {})
        and off["data"]["groups"] == back["data"]["groups"],
        "through the API, a curator takes the decisions off the list, and no group changes",
        json.dumps(dismissed)[:300],
    )


def check_declined_list(
    base: str,
    curator: Session,
    reader: Session,
    act: Callable[..., dict],
    mw: Path,
    work: Path,
    second: dict,
    kept: str,
    wanderer: str,
    post: Callable[[dict, list[tuple[str, str]]], tuple[int, str, str]],
) -> None:
    """The list of what curators turned down, by the rules of the README: on the
    page of the group's proposals, for curators only, with a link from the result
    view; taking a decline back through the form is an edit with its own summary
    that leaves the proposal where it is, after which an import would suggest it
    again; the same form again is refused as a conflict, and the API refuses a
    decline that is no longer there; undo turns the suggestion down again."""
    special = f"Special:BenangMerah/{CARRY_WIKITHON}"

    def latest() -> dict:
        return latest_revision(curator, CARRY_RESULT_PAGE)

    start = latest()
    _, _, members = curator.get("index.php", title=special, uselang="en", **{"bm-members": kept})
    _, _, view = curator.get("index.php", title=special, uselang="en")
    _, _, public = reader.get("index.php", title=special, uselang="en", **{"bm-members": kept})
    _, _, public_view = reader.get("index.php", title=special, uselang="en")
    form = form_for(members, "declined", kept)
    to_list = link(view, f"1 suggestion turned down for group {kept}")
    check(
        form is not None
        and form["fields"].get("bm-proposals[]") == wanderer
        and 'id="ext-benangmerah-declined"' in members
        and 'id="bm-declined-1"' in members
        and ("bm-op", "undecline") in form["buttons"]
        and to_list is not None
        and to_list.endswith("#ext-benangmerah-declined")
        and f"bm-members={kept}" in to_list
        and "ext-benangmerah-declined" not in public
        and f"turned down for group {kept}" not in public_view,
        f"the proposal turned down for {kept} is listed with a box and a button that takes the "
        "decline back, and the result view links to the list, for curators only",
    )
    if form is None:
        return
    status, url, html = post(form, [("bm-op", "undecline")])
    check(
        status == 200
        and "bm-saved=" not in url
        and "Choose the proposals turned down." in html
        and latest()["revid"] == start["revid"],
        "taking a decline back without choosing one saves nothing, and says why",
        content_of(html)[:300],
    )
    status, url, html = post(form, [("bm-proposals[]", wanderer), ("bm-op", "undecline")])
    back = latest()
    summary = f"Benang Merah: took back turning down 1 suggested proposal for group {kept}"
    check(
        status == 200
        and "bm-saved=" in url
        and f"bm-members={kept}" in url
        and summary in html
        and back["comment"] == summary
        and "benangmerah-curation" in back["tags"]
        and "declined" not in group(back, kept)["curation"]
        and "suggested" not in group(back, kept)["curation"]
        and places(back).get(wanderer) == "unique"
        and 'id="ext-benangmerah-declined"' not in html,
        "a curator takes the decline back through the form, as an edit with its summary, and "
        "the proposal stays where it is, not suggested until an import suggests it",
        back["comment"],
    )
    dry = import_data(mw, work, second, "--dry-run")
    check(
        dry.returncode == 0
        and "1 suggestion for kept groups" in dry.stdout
        and latest()["revid"] == back["revid"],
        "the next import would suggest the proposal again",
        (dry.stderr + dry.stdout)[-300:],
    )
    status, url, html = post(form, [("bm-proposals[]", wanderer), ("bm-op", "undecline")])
    again = act("undecline", kept, proposals=wanderer)
    check(
        status == 200
        and "bm-saved=" not in url
        and "Someone else changed" in html
        and "benangmerah-error-notdeclined" in error_codes(again)
        and latest()["revid"] == back["revid"],
        "taking the decline back again from the revision seen before is refused as a "
        "conflict, and through the API because it is no longer turned down",
        content_of(html)[:300],
    )
    answer = curator.api(
        action="edit", title=CARRY_RESULT_PAGE, undo=str(back["revid"]), token=curator.token()
    )
    check(
        answer.get("edit", {}).get("result") == "Success"
        and group(latest(), kept)["curation"].get("declined") == [wanderer],
        "undo turns the suggestion down again",
        json.dumps(answer)[:300],
    )


def check_regrouping_forms(base: str, curator: Session, one: str, other: str, seen: dict) -> None:
    """The same through the forms: the page that lists a group's proposals, or
    the unique voices, gives a curator a box for each, a line on how close each
    is, and one menu of where to move the chosen ones; readers see the list only."""
    special = f"Special:BenangMerah/{REGROUP_WIKITHON}"

    def post(form: dict, pairs: list[tuple[str, str]]) -> tuple[int, str, str]:
        """Post a form with the chosen boxes, which share one name."""
        fields = [
            (name, value) for name, value in form["fields"].items() if name != "bm-proposals[]"
        ]
        action = urllib.parse.urljoin(base + "/", form["attrs"]["action"])
        body = urllib.parse.urlencode(fields + pairs).encode("utf-8")
        return curator._open(urllib.request.Request(action, data=body))

    status, _, html = curator.get("index.php", title=special, uselang="en", **{"bm-members": one})
    form = form_for(html, "move", one)
    menu = form["menus"].get("bm-into", []) if form else []
    check(
        status == 200
        and form is not None
        and "bm-proposals[]" in form["fields"]
        and {("bm-op", "move"), ("bm-op", "split")} <= set(form["buttons"])
        and menu[:2] == ["", "unique"]
        and other in menu
        and one not in menu
        and "similarity to the rest of the group the engine drew" in html
        and "moved here by a curator, so the engine did not measure it" in html,
        f"the list of {one}'s proposals gives a curator a box for each, how close each is, "
        "and a menu that starts empty",
    )
    check(
        "Similarity is how alike a proposal is, on average, to the proposals of a group" in html
        and "The grouping threshold of this result is " in html
        and html.find("Similarity is how alike") < html.find("similarity to the rest of the group"),
        "a line above the list says what the similarity measures and gives the result's"
        " grouping threshold to compare it with",
    )

    def combined(revision: dict, group_id: str) -> int:
        """How many proposals a group holds, with those of the groups merged into it."""
        return sum(
            len(entry["members"])
            for entry in revision["data"]["groups"]
            if entry["id"] == group_id or entry.get("curation", {}).get("merged_into") == group_id
        )

    sizes = {
        group_id: int(found.group(1))
        for group_id, text in re.findall(r'<option value="(g\d+)">(.*?)</option>', html)
        if (found := re.search(r"\((\d+) proposals?\)", text))
    }
    check(
        other in sizes
        and all(size == combined(seen, group_id) for group_id, size in sizes.items()),
        "the menu gives each group its size, every proposal of which may be shown",
        json.dumps(sizes),
    )
    if form is None:
        return
    first, second, third = group(seen, one)["members"][:3]
    status, url, html = post(form, [("bm-proposals[]", first), ("bm-into", ""), ("bm-op", "move")])
    check(
        status == 200
        and "bm-saved=" not in url
        and "Choose where to move the proposals" in html
        and re.search(rf'value="{re.escape(first)}"[^>]*\bchecked', html) is not None
        and latest_revision(curator, REGROUP_RESULT_PAGE)["revid"] == seen["revid"],
        "a move without a place is refused on the list it came from, with the box still checked",
        content_of(html)[:300],
    )
    status, url, html = post(
        form, [("bm-proposals[]", first), ("bm-into", other), ("bm-op", "move")]
    )
    moved = latest_revision(curator, REGROUP_RESULT_PAGE)
    check(
        status == 200
        and "bm-saved=" in url
        and f"bm-members={one}" in url
        and f"Benang Merah: moved 1 proposal from group {one} to group {other}" in html
        and first in group(moved, other)["members"],
        f"a move through the form saves, and the list of {one}'s proposals shows again",
        content_of(html)[:300],
    )
    form = form_for(html, "move", one)
    status, url, html = post(
        form or {"fields": {}, "attrs": {"action": ""}},
        [("bm-proposals[]", second), ("bm-proposals[]", third), ("bm-op", "split")],
    )
    split = latest_revision(curator, REGROUP_RESULT_PAGE)
    check(
        status == 200
        and "bm-saved=" in url
        and any(entry["members"] == [second, third] for entry in split["data"]["groups"])
        and "made a new group" in split["comment"],
        "the button for a new group makes one of the chosen proposals, with no place chosen",
        split["comment"],
    )

    status, _, html = curator.get(
        "index.php", title=special, uselang="en", **{"bm-members": "unique"}
    )
    voices = form_for(html, "move", "unique")
    check(
        status == 200
        and voices is not None
        and "unique" not in voices["menus"].get("bm-into", [])
        and "closest group: " in html
        and "below the grouping threshold of " in html
        and "Similarity is how alike a proposal is" in html,
        "the list of unique voices gives a curator a box for each, and each one's closest group, "
        "below the grouping threshold, under a line on what the similarity measures",
        content_of(html)[:300],
    )
    status, _, html = Session(base).get(
        "index.php", title=special, uselang="en", **{"bm-members": one}
    )
    check(
        status == 200
        and form_for(html, "move", one) is None
        and 'name="bm-proposals[]"' not in html
        and "similarity to the rest" not in html
        and "Similarity is how alike" not in html,
        "a reader sees the list of proposals without boxes or similarities",
    )


def check_wikitext_in_ids(base: str, credentials: dict[str, str]) -> None:
    """What a curator sends, and a proposal id in a page a curator saves, shows
    in an error as the text it is: never as a link, a template or bold type."""
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    before = latest_revision(curator, RESULT_PAGE)

    def said(answer: dict, code: str) -> str:
        """The HTML of the API's error with this code, or "" without one."""
        return next(
            (
                str(error.get("html", ""))
                for error in answer.get("errors", [])
                if error.get("code") == code
            ),
            "",
        )

    def as_text(html: str) -> bool:
        return WIKITEXT_ID in unescape(html) and 'title="Special:Version"' not in html

    calls = {
        "a group id": ({"op": "confirm", "group": WIKITEXT_ID}, "nogroup"),
        "the group to merge into": (
            {"op": "merge", "group": "g1", "into": WIKITEXT_ID},
            "nogroup",
        ),
        "a language code": (
            {"op": "rename", "group": "g1", "lang": WIKITEXT_ID, "label": "Smoke test"},
            "label-lang",
        ),
        "a group id with a revision of another page": (
            {"op": "confirm", "group": WIKITEXT_ID, "baserevid": "1"},
            "conflict",
        ),
    }
    for what, (params, code) in calls.items():
        answer = curator.api(
            action="benangmerah",
            wikithon=EXAMPLE,
            errorformat="html",
            token=curator.token(),
            **params,
        )
        check(
            as_text(said(answer, f"benangmerah-error-{code}")),
            f"the API's error shows {what} with wikitext in it as text",
            json.dumps(answer)[:300],
        )

    path = f"Special:BenangMerah/{EXAMPLE}"
    _, _, html = curator.get("index.php", title=path, uselang="en")
    review = form_for(html, "review", "g1")
    check(review is not None, "a curator sees the form that confirms g1")
    for what, values in (
        ("a group id", {"bm-group": WIKITEXT_ID, "bm-op": "confirm"}),
        ("an operation", {"bm-op": WIKITEXT_ID}),
    ):
        status, url, page = submit(curator, base, review, **values)
        check(
            status == 200 and "bm-saved=" not in url and as_text(content_of(page)),
            f"the form's error shows {what} with wikitext in it as text",
            content_of(page)[:300],
        )
    _, _, page = curator.get("index.php", title=path, uselang="en", **{"bm-members": WIKITEXT_ID})
    check(
        as_text(content_of(page)),
        "asked for the proposals of a group id with wikitext in it, the view shows the id as text",
    )

    data = json.loads(json.dumps(before["data"]))
    data["groups"][0]["members"] = [WIKITEXT_ID] * len(data["groups"][0]["members"])
    answer = curator.api(
        action="edit",
        title=RESULT_PAGE,
        text=json.dumps(data, ensure_ascii=False, indent="\t"),
        summary="Smoke test: a proposal id with wikitext in it, listed twice",
        errorformat="html",
        token=curator.token(),
    )
    check(
        as_text(said(answer, "benangmerah-validation-repeated"))
        and latest_revision(curator, RESULT_PAGE)["revid"] == before["revid"],
        "an edit that lists a proposal id with wikitext in it twice is refused, and the error"
        " shows the id as text",
        json.dumps(answer)[:300],
    )


def check_read_only(
    base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str]
) -> None:
    """While the wiki is read-only, each way of saving a result says so, with
    the reason the administrator gave, and saves nothing."""
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    path = f"Special:BenangMerah/{EXAMPLE}"
    _, _, html = curator.get("index.php", title=path, uselang="en")
    form = form_for(html, "note", "g1")
    token = curator.token()
    before = latest_revision(curator, RESULT_PAGE)["revid"]
    lock = work / READ_ONLY_FILE
    lock.write_text(READ_ONLY_REASON, encoding="utf-8")
    try:
        _, _, html = curator.get("index.php", title=path, uselang="en")
        check(
            READ_ONLY_REASON in html and form is not None,
            "a curator sees on Special:BenangMerah that the wiki is read-only, and why",
        )
        status, url, html = submit(curator, base, form, **{"bm-note": "Smoke test read-only note"})
        check(
            status == 200
            and "bm-saved=" not in url
            and READ_ONLY_REASON in html
            and "Smoke test read-only note</textarea>" in html,
            "the form says the wiki is read-only, with the reason, and keeps the typed note",
            content_of(html)[:300],
        )
        answer = curator.api(
            action="benangmerah", wikithon=EXAMPLE, op="confirm", group="g1", token=token
        )
        check(
            "readonly" in error_codes(answer),
            "the API refuses a curator action while the wiki is read-only",
            json.dumps(answer)[:300],
        )
        done = import_data(mw, work, made_for(root, READ_ONLY_WIKITHON))
        said = done.stdout + done.stderr
        check(
            done.returncode != 0
            and READ_ONLY_REASON in said
            and "missing" in page_info(curator, f"BenangMerah:{READ_ONLY_WIKITHON}")[0],
            "importClusters.php saves nothing while the wiki is read-only, and says why",
            said[-400:],
        )
        _, _, html = curator.get("index.php", title="Special:BenangMerahConsent", uselang="en")
        check(READ_ONLY_REASON in html, "the consent page says the wiki is read-only, and why")
        check(
            latest_revision(curator, RESULT_PAGE)["revid"] == before,
            "nothing was saved on the result while the wiki was read-only",
        )
    finally:
        lock.unlink(missing_ok=True)


def check_empty_results(
    base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str], smw: bool
) -> None:
    """An export for a Wikithon id that no page names stops and writes nothing,
    and a result without proposals replaces one with proposals only with --force."""
    if smw:
        output = work / "smoke-misspelt.jsonl"
        output.unlink(missing_ok=True)
        answer = export_wikithon(mw, MISSPELT, "--output", str(output))
        check(
            answer.returncode != 0
            and not output.exists()
            and "No page has" in answer.stderr
            and "Check the spelling of --wikithon" in answer.stderr,
            "an export for a misspelt Wikithon id stops, says so, and writes nothing",
            answer.stderr[-400:],
        )
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    full = made_for(root, EMPTY_WIKITHON)
    empty = json.loads(json.dumps(full))
    empty["summary"] = {
        "responses_total": 0,
        "responses_grouped": 0,
        "responses_unique": 0,
        "responses_flagged": 0,
        "languages": {},
    }
    empty["groups"], empty["unique"], empty["flags"] = [], [], []
    delete_pages(admin, EMPTY_RESULT_PAGE)
    try:
        done = import_data(mw, work, full)
        if done.returncode != 0:
            raise SystemExit(f"FAILED: could not import {EMPTY_RESULT_PAGE}: {done.stderr}")
        before = latest_revision(admin, EMPTY_RESULT_PAGE)["revid"]
        done = import_data(mw, work, empty)
        said = done.stdout + done.stderr
        check(
            done.returncode != 0
            and "This result has no proposals, but" in said
            and "--force" in said
            and latest_revision(admin, EMPTY_RESULT_PAGE)["revid"] == before,
            "importClusters.php does not replace a result with proposals by one without any",
            said[-400:],
        )
        done = import_data(mw, work, empty, "--force")
        check(
            done.returncode == 0
            and latest_revision(admin, EMPTY_RESULT_PAGE)["data"]["summary"]["responses_total"]
            == 0,
            "with --force it does",
            (done.stdout + done.stderr)[-400:],
        )
        anon = Session(base)
        views = [
            anon.get("index.php", title=f"Special:BenangMerah/{EMPTY_WIKITHON}", uselang="en"),
            anon.get("index.php", title=EMPTY_RESULT_PAGE, uselang="en"),
        ]
        check(
            all(
                status == 200
                and "This result holds no proposals, so there was nothing to group." in html
                and "No groups were formed." not in html
                for status, _, html in views
            ),
            "the views of a result without proposals say it holds none",
        )
    finally:
        delete_pages(admin, EMPTY_RESULT_PAGE)


def check_screening_reasons(
    base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str]
) -> None:
    """What the engine's screening found is for curators with the consent right
    only. The wiki's copy of a result gives read_first in its place, however the
    result arrives, and the wiki keeps the reasons apart from the page, where only
    their view reads them.
    Then, with the result kept from readers who are not curators, the list of
    results leaves it out for them, and a page that embeds it links to it."""
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    anon = Session(base)
    messages = json.loads((root / "mediawiki/BenangMerah/i18n/en.json").read_text(encoding="utf-8"))
    said = {reason: messages[f"benangmerah-flag-{reason}"] for reason in SCREENING}
    path = f"Special:BenangMerah/{REASONS_WIKITHON}"

    def found(text: str) -> list[str]:
        """What a text says of the screening: a reason, the note or the mask."""
        names = [f'"{reason}"' for reason in SCREENING] + ['"masked"', REASONS_NOTE]
        return [name for name in names if name in text]

    def links_to_result(html: str) -> bool:
        """Whether a page links to the result, and not only to the one from the XML import."""
        pattern = re.escape(f"Special:BenangMerah/{REASONS_WIKITHON}") + r'["&]'
        return re.search(pattern, html) is not None

    def listed(session: Session) -> bool:
        """Whether some page of the list of results links to the result."""
        for offset in range(0, 1000, 50):
            _, _, page = session.get(
                "index.php", title="Special:BenangMerah", uselang="en", **{"bm-offset": str(offset)}
            )
            if links_to_result(urllib.parse.unquote(page)):
                return True
            shown = re.search(r"Showing results \d+ to (\d+) of (\d+)\.", page)
            if not shown or shown.group(1) == shown.group(2):
                return False
        return False

    def flags_table(html: str) -> str:
        table = re.search(
            r'<table class="wikitable ext-benangmerah-flags">(.*?)</table>', html, re.DOTALL
        )
        return unescape(table.group(1)) if table else ""

    # The engine's result for the example, with every screening reason, a note and a masked quote.
    engine = made_for(root, REASONS_WIKITHON)
    engine["generated_at"] = made_now()
    engine["flags"] += [
        {
            "response_id": "WikithonResponse:Contoh_konselor_teman",
            "reasons": ["personal_data", "link"],
            "detail": REASONS_NOTE,
        },
        {
            "response_id": QUOTED_RESPONSE,
            "reasons": ["needs_care", "unscreened_script", "too_long"],
        },
    ]
    engine["summary"]["responses_flagged"] = len({flag["response_id"] for flag in engine["flags"]})
    engine["groups"][0]["representatives"][0]["masked"] = True

    delete_pages(admin, REASONS_RESULT_PAGE, REASONS_IMPORTED_PAGE, REASONS_ISSUE_PAGE)
    try:
        answer = import_data(mw, work, engine)
        check(
            answer.returncode == 0
            and "read_first in place of the screening reasons of 2 proposals" in answer.stdout,
            "importClusters.php saves a result with screening reasons, and says that the page"
            " gives read_first in their place",
            (answer.stdout + answer.stderr)[-400:],
        )
        stored = latest_revision(anon, REASONS_RESULT_PAGE)
        _, _, raw = anon.get("index.php", title=REASONS_RESULT_PAGE, action="raw")
        held = {flag["response_id"]: flag for flag in stored["data"]["flags"]}
        check(
            not found(stored["slots"]["main"]["content"])
            and not found(raw)
            and held[QUOTED_RESPONSE] == {"response_id": QUOTED_RESPONSE, "reasons": ["read_first"]}
            and held["WikithonResponse:Contoh_konselor_teman"]["reasons"] == ["read_first"]
            and held["WikithonResponse:Contoh_judul_templat"]["reasons"] == ["empty", "placeholder"]
            and "detail" in held["WikithonResponse:Contoh_judul_templat"],
            "the result page gives read_first in place of the screening reasons, in the API and"
            " the raw view, without the engine's note or the mask, and keeps the other flags",
            ", ".join(found(raw)),
        )

        # A reader sees one line, and a curator the reasons, kept apart from the page.
        _, _, html = anon.get("index.php", title=path, uselang="en")
        reader = unescape(html)
        check(
            reader.count(NOT_QUOTED) == 1
            and "ext-benangmerah-flags" not in html
            and not [text for text in said.values() if text in reader]
            and REASONS_NOTE not in reader
            and "Contoh_judul_templat" not in html,
            "a reader sees one line saying that some proposals are not quoted, and no flagged"
            " proposal, reason or note",
        )
        _, _, html = anon.get("index.php", title=path, uselang="id")
        check(
            "Beberapa usulan tidak dikutip di sini." in unescape(html),
            "the line for readers speaks Indonesian with uselang=id",
        )
        other_settings(work, {"BenangMerahDevHidden": [QUOTED_RESPONSE, KONSELOR]})
        _, _, html = anon.get("index.php", title=path, uselang="en")
        check(
            total(html) == "1" and NOT_QUOTED not in unescape(html),
            "a reader who may read none of the proposals held back does not see that line",
            json.dumps(stats(html)),
        )
        other_settings(work, None)
        _, _, html = curator.get("index.php", title=path, uselang="en")
        table = flags_table(html)
        check(
            all(text in table for text in said.values())
            and f'<bdi lang="en">{REASONS_NOTE}</bdi>' in table
            and messages["benangmerah-flag-read_first"] not in table
            and NOT_QUOTED not in unescape(html),
            "a curator sees each screening reason and the engine's note, which the wiki keeps"
            " apart from the page",
            table[:600],
        )

        # An edit that puts a reason back is refused; a curator action saves none.
        data = json.loads(json.dumps(stored["data"]))
        next(f for f in data["flags"] if f["response_id"] == QUOTED_RESPONSE)["reasons"] = [
            "needs_care"
        ]
        answer = curator.api(
            action="edit",
            title=REASONS_RESULT_PAGE,
            text=json.dumps(data, ensure_ascii=False, indent="\t"),
            summary="Smoke test: put a screening reason back in the result",
            token=curator.token(),
        )
        check(
            "benangmerah-validation-reasons" in error_codes(answer)
            and latest_revision(anon, REASONS_RESULT_PAGE)["revid"] == stored["revid"],
            "an edit that puts a screening reason back in the result page is refused",
            ", ".join(error_codes(answer)),
        )
        answer = curator.api(
            action="benangmerah",
            wikithon=REASONS_WIKITHON,
            op="confirm",
            group="g1",
            token=curator.token(),
        )
        if answer.get("benangmerah", {}).get("result") != "Success":
            raise SystemExit(f"FAILED: could not confirm g1 of {REASONS_WIKITHON}: {answer}")
        _, _, html = curator.get("index.php", title=path, uselang="en")
        revisions = every_revision(anon, REASONS_RESULT_PAGE)
        check(
            len(revisions) == 2
            and not [rev for rev in revisions if found(rev["slots"]["main"]["content"])]
            and all(text in flags_table(html) for text in said.values()),
            "after a curator action, no revision of the result page names a reason, and the"
            " curator still sees them",
        )
        dump = run_maintenance(mw, "dumpBackup", "--full", "--quiet").stdout
        check(
            f"<title>{REASONS_RESULT_PAGE.replace('_', ' ')}</title>" in dump
            and REASONS_NOTE not in dump,
            "an XML dump of the wiki holds the result page, and not the engine's note",
        )

        # An XML import drops them on the way in, and the curators' view says so.
        imported = json.loads(json.dumps(engine))
        imported["wikithon"]["id"] = REASONS_IMPORTED_WIKITHON
        file = work / "smoke-reasons.xml"
        file.write_text(
            result_dump(
                [(REASONS_IMPORTED_PAGE, imported)], "Smoke test: a result with screening reasons"
            ),
            encoding="utf-8",
        )
        run_maintenance(mw, "importDump", "--username-prefix=smoke", str(file))
        file.unlink()
        content = latest_revision(admin, REASONS_IMPORTED_PAGE)["slots"]["main"]["content"]
        _, _, html = curator.get(
            "index.php", title=f"Special:BenangMerah/{REASONS_IMPORTED_WIKITHON}", uselang="en"
        )
        table = flags_table(html)
        check(
            not found(content)
            and '"read_first"' in content
            and messages["benangmerah-flag-read_first"] in table
            and messages["benangmerah-flag-reasons-missing"] in table,
            "an XML import drops the screening reasons too, and a curator sees read_first and"
            " that the reasons are not recorded",
            ", ".join(found(content)),
        )

        # A wiki can keep a result from some readers, as an extension such as Lockdown does.
        other_settings(work, {"BenangMerahDevHidden": [REASONS_RESULT_PAGE]})
        answer = admin.api(
            action="edit",
            title=REASONS_ISSUE_PAGE,
            text=f"{{{{#benangmerah:{REASONS_WIKITHON}}}}}\n\nEverything here is synthetic.",
            summary="Smoke test: embed a result that not every reader may read",
            token=admin.token(),
        )
        if "newrevid" not in answer.get("edit", {}):
            raise SystemExit(f"FAILED: could not write {REASONS_ISSUE_PAGE}: {answer}")
        _, _, html = anon.get("index.php", title=REASONS_ISSUE_PAGE, uselang="en")
        embed = unescape(html)
        check(
            "ext-benangmerah-embed-restricted" in html
            and links_to_result(urllib.parse.unquote(embed))
            and "not every reader of this page may read the result" in embed
            and GROUP_LABEL not in embed,
            "a page that embeds a result that not every reader may read links to it, and does"
            " not show its groups",
        )
        status, _, html = anon.get("index.php", title=path, uselang="en")
        check(
            not listed(anon) and listed(curator) and "ext-benangmerah-group" not in html,
            "the list of results leaves it out for a reader who may not read it, and the result"
            " view does not show it to them",
            str(status),
        )
    finally:
        other_settings(work, None)
        # A failure above is the one to report.
        with contextlib.suppress(SystemExit):
            delete_pages(admin, REASONS_RESULT_PAGE, REASONS_IMPORTED_PAGE, REASONS_ISSUE_PAGE)


def reading_box(html: str) -> str:
    """The reading box of a proposal page, or "" without one."""
    start = html.find('<aside class="ext-benangmerah ext-benangmerah-reading"')
    return "" if start < 0 else html[start : html.find("</aside>", start) + len("</aside>")]


def linked_pages(html: str) -> list[str]:
    """The pages a part of a page links to, as titles with underscores."""
    pages = []
    for href in re.findall(r'<a href="([^"]*)"', html):
        path = urllib.parse.unquote(unescape(href))
        found = re.search(r"title=([^&]+)", path) or re.search(r"/index\.php/([^?]+)", path)
        if found:
            pages.append(found.group(1))
    return pages


def check_reading_box(
    base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str], smw: bool
) -> None:
    """The reading box is off by default. Turned on, a proposal's page lists the
    close proposals in other languages that may be shown now, linked, with
    their titles (their page names without Semantic MediaWiki) and languages,
    and none that the result flags for personal data, that waits for a
    reviewer or that has no page; it follows a page that moved, tells browsers
    and caches not to keep the page, and drops a proposal at once when its
    author says no. A curator sees the same close proposals under each proposal
    on the page of the group's proposals, whether the box is on or not, and a
    reader sees none there."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    writer = Session(base)
    writer.login(credentials["WRITER_USER"], credentials["WRITER_PASS"])
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    anon = Session(base)
    pages = (READING_PAGE, READING_MOVED_PAGE, READING_CLOSE, READING_SCREENED, READING_UNREVIEWED)

    def clean_up() -> None:
        other_settings(work, None)
        for title in (*pages, READING_RESULT_PAGE):
            admin.api(
                action="delete", title=title, reason="Smoke test: clean up", token=admin.token()
            )

    def write(title: str, lang: str, heading: str, words: str, consent: str) -> None:
        params = {
            "wikithon": READING_WIKITHON,
            f"title_{lang}": heading,
            f"text_{lang}": words,
            "consent": consent,
            "synthetic": "yes",
        }
        text = "{{WikithonResponse\n" + "".join(f"|{k}={v}\n" for k, v in params.items()) + "}}"
        answer = writer.api(
            action="edit",
            title=title,
            text=text,
            summary=f"Smoke test: a synthetic proposal for the reading box, consent {consent}",
            token=writer.token(),
        )
        if "newrevid" not in answer.get("edit", {}):
            raise SystemExit(f"FAILED: could not write {title}: {answer}")

    def box(title: str, lang: str = "en", session: Session | None = None) -> str:
        status, _, html = (session or anon).get("index.php", title=title, uselang=lang)
        if status != 200:
            raise SystemExit(f"FAILED: {title} answered {status}")
        return reading_box(html)

    def close_lines(session: Session, lang: str = "en") -> list[str]:
        """What the page of group g1's proposals on Special:BenangMerah says under
        each of them about its close proposals in other languages."""
        path = f"Special:BenangMerah/{READING_WIKITHON}"
        status, _, html = session.get("index.php", title=path, uselang=lang, **{"bm-members": "g1"})
        if status != 200:
            raise SystemExit(f"FAILED: {path} answered {status}")
        return re.findall(
            r'<div class="ext-benangmerah-member-note ext-benangmerah-member-close">(.*?)</div>',
            html,
            re.S,
        )

    def plain(html: str) -> str:
        return " ".join(unescape(re.sub(r"<[^>]+>", "", html)).split())

    clean_up()
    try:
        write(
            READING_PAGE,
            "id",
            "Usulan sintetis untuk kotak bacaan",
            "Ini usulan sintetis untuk menguji kotak bacaan.",
            "yes",
        )
        write(
            READING_CLOSE,
            "jv",
            READING_CLOSE_TITLE,
            "Iki usulan sintetis kanggo nguji kothak wacan.",
            "yes",
        )
        write(
            READING_SCREENED,
            "en",
            "Synthetic proposal the result flags",
            "A synthetic proposal that the result flags for personal data.",
            "yes",
        )
        write(
            READING_UNREVIEWED,
            "en",
            "Synthetic proposal that waits for a review",
            "A synthetic proposal that no reviewer has accepted.",
            "yes",
        )
        example = (root / "docs/examples/clusters.json").read_text(encoding="utf-8")
        for old, new in (
            ("WikithonResponse:Contoh_ruang_curhat", READING_PAGE),
            ("WikithonResponse:Contoh_konselor_teman", READING_CLOSE),
            ("WikithonResponse:Contoh_judul_templat", "WikithonResponse:Smoke_test_reading_empty"),
        ):
            example = example.replace(old, new)
        result = json.loads(example)
        result["wikithon"]["id"] = READING_WIKITHON
        result["generated_at"] = made_now()
        others = (READING_SCREENED, READING_UNREVIEWED, READING_MISSING)
        result["unique"] += [{"response_id": other, "lang": "en"} for other in others]
        result["summary"]["responses_unique"] += len(others)
        result["summary"]["responses_total"] += len(others)
        languages = result["summary"]["languages"]
        languages["en"] = languages.get("en", 0) + len(others)
        result["flags"].append({"response_id": READING_SCREENED, "reasons": ["personal_data"]})
        result["summary"]["responses_flagged"] += 1
        result["neighbours"] = {
            READING_PAGE: [
                {"response_id": READING_CLOSE, "lang": "jv", "similarity": 0.62},
                {"response_id": READING_SCREENED, "lang": "en", "similarity": 0.6},
                {"response_id": READING_UNREVIEWED, "lang": "en", "similarity": 0.58},
            ],
            READING_CLOSE: [
                {"response_id": READING_PAGE, "lang": "id", "similarity": 0.62},
                {"response_id": READING_MISSING, "lang": "en", "similarity": 0.57},
            ],
        }
        path = work / "reading.clusters.json"
        path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        run_maintenance(mw, "BenangMerah:importClusters", str(path))
        path.unlink()
        run_maintenance(mw, "runJobs")

        check(box(READING_PAGE) == "", "the reading box is off by default")
        lines = close_lines(curator)
        check(
            [linked_pages(line) for line in lines] == [[READING_CLOSE], [READING_PAGE]]
            and "(Javanese, this group)" in plain(lines[0])
            and "(Indonesian, this group)" in plain(lines[1]),
            "a curator sees, under each proposal of the group on Special:BenangMerah, its close"
            " proposal in another language, linked, with its language and where it is, and none"
            " that the result flags, that waits for a reviewer or that has no page",
            json.dumps(lines)[:800],
        )
        check(
            "(bahasa Jawa, kelompok ini)" in plain(" ".join(close_lines(curator, "id"))),
            "in Indonesian with uselang=id",
        )
        check(not close_lines(anon), "a reader sees no close proposals there")
        other_settings(work, {"BenangMerahReadingBox": True})

        shown = box(READING_PAGE)
        named = READING_CLOSE_TITLE if smw else READING_CLOSE.replace("_", " ")
        check(
            'aria-labelledby="ext-benangmerah-reading-heading"' in shown
            and '<h2 id="ext-benangmerah-reading-heading">Close proposals in other languages</h2>'
            in shown
            and linked_pages(shown) == [READING_CLOSE]
            and f">{named}</a>, in Javanese" in shown
            and (not smw or 'lang="jv"' in shown)
            and "not a judgement of anyone" in shown,
            "turned on, a proposal's page lists its close proposal in a labelled box, linked, with"
            + (" its title" if smw else " its page name")
            + " and language, and a note on what close means",
            shown[:800],
        )
        check(
            not any(
                other.split(":", 1)[1] in shown
                for other in (READING_SCREENED, READING_UNREVIEWED, READING_MISSING)
            ),
            "it lists no proposal that the result flags for personal data, that waits for a"
            " reviewer or that has no page",
        )
        indonesian = box(READING_PAGE, "id")
        check(
            "Usulan serupa dalam bahasa lain" in indonesian and ", dalam bahasa Jawa" in indonesian,
            "the reading box speaks Indonesian with uselang=id",
        )
        check(
            "no-store" in cache_control(anon, READING_PAGE),
            "a page with the reading box tells browsers and caches not to keep it",
        )
        check(
            linked_pages(box(READING_CLOSE)) == [READING_PAGE],
            "the close proposal's page lists the first one, and not the one without a page",
        )
        # A wiki can keep a result from some readers, as an extension such as
        # Lockdown does; the box then leaves out what the result says, for them.
        other_settings(
            work, {"BenangMerahReadingBox": True, "BenangMerahDevHidden": [READING_RESULT_PAGE]}
        )
        check(
            box(READING_PAGE) == ""
            and linked_pages(box(READING_PAGE, session=admin)) == [READING_CLOSE],
            "a reader who may not read the result gets no box from it, and one who may still does",
        )
        other_settings(work, {"BenangMerahReadingBox": True})

        answer = admin.api(
            action="move",
            **{"from": READING_PAGE},
            to=READING_MOVED_PAGE,
            reason="Smoke test: move a proposal",
            noredirect="1",
            token=admin.token(),
        )
        if "move" not in answer:
            raise SystemExit(f"FAILED: could not move {READING_PAGE}: {answer}")
        if smw:
            run_maintenance(mw, "SemanticMediaWiki:rebuildData", f"--page={READING_MOVED_PAGE}")
        run_maintenance(mw, "runJobs")
        check(
            linked_pages(box(READING_MOVED_PAGE)) == [READING_CLOSE]
            and linked_pages(box(READING_CLOSE)) == [READING_MOVED_PAGE],
            "after a move, the proposal's new page keeps its box, and the close one links there",
        )
        check(
            [linked_pages(line) for line in close_lines(curator)]
            == [[READING_CLOSE], [READING_MOVED_PAGE]],
            "and what a curator sees under the close proposal links there too",
        )

        write(
            READING_CLOSE,
            "jv",
            READING_CLOSE_TITLE,
            "Iki usulan sintetis kanggo nguji kothak wacan.",
            "no",
        )
        run_maintenance(mw, "runJobs")
        check(
            box(READING_MOVED_PAGE) == "" and box(READING_CLOSE) == "",
            "when the close proposal's author says no, it leaves the box at once, and its own"
            " page shows none",
        )
        check(
            not close_lines(curator),
            "and what a curator sees under the proposals of the group",
        )

        # The engine's own neighbours for the synthetic Wikithon, if it kept any. The
        # wiki's copy gives read_first in place of the screening reasons.
        engine = latest_revision(anon, SYNTHETIC_RESULT_PAGE)["data"]
        screened = {
            flag["response_id"]
            for flag in engine["flags"]
            if {*SCREENING, "read_first"} & set(flag["reasons"])
        }
        mine = next(
            (
                (proposal, [p["response_id"] for p in pointers][:3])
                for proposal, pointers in engine.get("neighbours", {}).items()
                if proposal not in screened
                and pointers
                and not {p["response_id"] for p in pointers[:3]} & screened
            ),
            None,
        )
        if mine is None:
            print("[smoke] The engine kept no neighbours for the synthetic Wikithon here.")
        else:
            listed = linked_pages(box(mine[0]))
            check(
                bool(listed) and all(page in mine[1] for page in listed),
                f"with the engine's own result, the page of {mine[0]} lists"
                f" {len(listed)} of its close proposals",
                ", ".join(listed),
            )
    finally:
        # A failure above is the one to report.
        with contextlib.suppress(SystemExit):
            clean_up()


def check_extensions(anon: Session, smw: bool) -> None:
    """The wiki runs Benang Merah and Approved Revs, with or without Semantic
    MediaWiki as expected."""
    extensions = anon.api(action="query", meta="siteinfo", siprop="extensions")
    names = {extension.get("name") for extension in extensions["query"]["extensions"]}
    check(
        "BenangMerah" in names
        and "Approved Revs" in names
        and ("SemanticMediaWiki" in names) == smw,
        "the wiki runs Benang Merah and Approved Revs "
        + ("with" if smw else "without")
        + " Semantic MediaWiki",
    )


def check_export_needs_smw(mw: Path) -> None:
    """Without Semantic MediaWiki, the export stops before it reads anything."""
    result = subprocess.run(
        ["php", "maintenance/run.php", "BenangMerah:exportResponses"],
        cwd=mw,
        capture_output=True,
        text=True,
        check=False,
    )
    check(
        result.returncode != 0
        and not result.stdout.strip()
        and '"SemanticMediaWiki" extension must be installed' in result.stderr,
        "exportResponses.php writes nothing and says it needs Semantic MediaWiki",
        result.stderr.strip()[:200],
    )


def notices_from_extension(log: Path) -> list[str]:
    """First lines of the PHP warnings and deprecation notices the extension caused.

    MediaWiki logs each notice as a line with the request URL and the message,
    then a backtrace. The URL can name BenangMerah whatever caused the notice,
    so only the message counts: for a deprecation, MediaWiki names the caller
    there, or the extension that handles a deprecated hook. A warning belongs
    to the file of the first frame that has one, where it was raised.
    """
    entries: list[list[str]] = []
    for line in log.read_text(errors="replace").splitlines() if log.exists() else []:
        if LOG_ENTRY.match(line):
            entries.append([line])
        elif entries:
            entries[-1].append(line)
    ours = []
    for head, *trace in entries:
        message = head.partition("   PHP ")[2]
        if message.startswith("Deprecated:"):
            caused = "BenangMerah" in message
        else:
            frames = [f for f in trace if f.startswith("#") and "[internal function]" not in f]
            caused = bool(frames) and "/BenangMerah/" in frames[0]
        if caused:
            ours.append(head)
    return ours


def check_notices(mw: Path, work: Path) -> None:
    """Since setup.sh started, the extension raised no PHP warning or deprecation notice."""
    log = work / "logs" / "error.log"
    # A notice of the smoke test's own shows that notices do reach the log, so
    # an empty log means there were none.
    subprocess.run(
        ["php", "maintenance/run.php", "eval"],
        cwd=mw,
        input='trigger_error( "Smoke test notice", E_USER_NOTICE );\n',
        capture_output=True,
        text=True,
        check=False,
    )
    logged = log.read_text(errors="replace") if log.exists() else ""
    check("PHP Notice: Smoke test notice" in logged, "MediaWiki logs PHP notices to logs/error.log")
    ours = notices_from_extension(log)
    check(
        not ours,
        "MediaWiki logged no PHP warning or deprecation notice from the extension",
        "\n".join(ours[:3])[:600],
    )


# Sizes of the synthetic Wikithons the measurements use, in proposals, and of
# one more whose result is larger than MediaWiki's default page size limit.
SCALE_SIZES = (72, 1000, 3000)
SCALE_OVER_LIMIT = 8000
# A list of many large results: how many, and how many proposals each names.
# Their Wikithons sort first, so they fill the first page of the list.
LARGE_RESULTS = 50
LARGE_RESULT_SIZE = 1000
LARGE_PREFIX = "Wikithon:Besar_"
# How many bytes of results a page of the list reads at most (WikithonPages::LIST_BYTES).
LIST_BYTES = 2 * 2**20
# The result whose curator's page of a group's proposals is timed with the most
# close proposals in other languages under each one (#356): its proposals, all
# grouped ones in one group, which lists 500 of them on a page.
CLOSE_SIZE = 1000
# PHP stops a request of the measurements after this many seconds.
BENCH_TIME_LIMIT = 120
# For this many seconds after a result changes, MediaWiki's object cache holds
# off what the views keep of it (WANObjectCache::HOLDOFF_TTL), so they decide
# again at each view until then.
HOLDOFF_SECONDS = 11


class BenchServer:
    """PHP's web server for the measurements, with a time limit on each request.

    The server that smoke.sh starts has none, so one slow view would hold up
    every request after it; this one gives up after BENCH_TIME_LIMIT seconds.
    """

    def __init__(self, mw: Path, log: Path) -> None:
        self.mw = mw
        self.log = log
        self.process: subprocess.Popen | None = None

    def __enter__(self) -> str:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        with self.log.open("a") as log:
            self.process = subprocess.Popen(
                [
                    "php",
                    "-d",
                    f"max_execution_time={BENCH_TIME_LIMIT}",
                    "-S",
                    f"127.0.0.1:{port}",
                    "-t",
                    str(self.mw),
                ],
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        for _ in range(100):
            try:
                urllib.request.urlopen(
                    f"{base}/api.php?action=query&format=json", timeout=5
                ).close()
                return base
            except OSError:
                time.sleep(0.2)
        raise SystemExit("FAILED: the web server for the measurements did not start")

    def __exit__(self, *_: object) -> None:
        if self.process:
            self.process.kill()
            self.process.wait()


def php_problem(body: str) -> str:
    """Why PHP stopped a request, when it says so."""
    if "Allowed memory size" in body:
        return "out of memory"
    if "Maximum execution time" in body:
        return f"stopped after {BENCH_TIME_LIMIT} s"
    return ""


def measure(
    session: Session, title: str, before: Callable[[], None] | None = None, **params: str
) -> dict:
    """Status, size and time of one view: the median of three runs, or one run
    when it fails or takes more than ten seconds. The time of the first run is
    kept too, for a view that is faster once something is cached. When given,
    before() runs before each run, untimed."""
    times: list[float] = []
    status, body = 0, ""
    for _ in range(3):
        if before:
            before()
        start = time.perf_counter()
        try:
            status, _, body = session.get("index.php", title=title, uselang="en", **params)
        except OSError:
            seconds = time.perf_counter() - start
            return {
                "status": 0,
                "bytes": 0,
                "seconds": seconds,
                "first": seconds,
                "problem": "no answer",
                "quotes": 0,
                "listed": 0,
                "close": 0,
            }
        times.append(time.perf_counter() - start)
        if status != 200 or times[-1] > 10:
            break
    return {
        "status": status,
        "bytes": len(body.encode("utf-8")),
        "seconds": statistics.median(times),
        "first": times[0],
        "problem": "" if status == 200 else php_problem(body) or f"HTTP {status}",
        "quotes": body.count('class="ext-benangmerah-original"'),
        "listed": body.count('class="ext-benangmerah-list-name"'),
        "close": body.count("ext-benangmerah-member-close"),
    }


def page_info(session: Session, *titles: str) -> list[dict]:
    pages = session.api(action="query", prop="info", titles="|".join(titles))["query"]["pages"]
    by_title = {page["title"].replace(" ", "_"): page for page in pages}
    return [by_title[title.replace(" ", "_")] for title in titles]


def stored(data: dict) -> int:
    """Bytes of a result as the wiki stores it: JSON indented with tabs, as
    MediaWiki's FormatJson writes it, without the proposals' words."""
    return len(json.dumps(data, ensure_ascii=False, indent="\t").encode("utf-8"))


def amount(count: int) -> str:
    return f"{count / 1e6:.1f} MB" if count >= 1e6 else f"{count / 1e3:.0f} kB"


def duration(seconds: float) -> str:
    return f"{seconds:.2f} s" if seconds < 10 else f"{seconds:.0f} s"


def view_cell(view: dict) -> str:
    if view["status"] == 200:
        return f"{amount(view['bytes'])} in {duration(view['seconds'])}"
    return f"failed ({view['problem']}) after {duration(view['seconds'])}"


def shown_groups(html: str) -> list[str]:
    """The ids of the groups a result view shows, in order."""
    return re.findall(r'id="ext-benangmerah-(g\d+)"', html)


def flag_rows(html: str) -> int:
    """How many flagged proposals the table of flags on a result view lists."""
    found = re.search(
        r'<table class="wikitable ext-benangmerah-flags">(.*?)</table>', html, re.DOTALL
    )
    return found.group(1).count("<tr>") - 1 if found else 0


def member_count(html: str) -> int:
    """How many proposals the page that lists a group's proposals shows."""
    found = re.search(r'<ol class="ext-benangmerah-member-list"[^>]*>(.*?)</ol>', html, re.DOTALL)
    return found.group(1).count("<li>") if found else 0


def bench_scale(mw: Path, work: Path, credentials: dict[str, str], smw: bool) -> None:
    """Measure the result views for 72, 1,000 and 3,000 synthetic proposals,
    then check that long lists come a page at a time and that a result too
    large for a page of the wiki is refused.

    The proposals are pages on the wiki, so the views link to them and quote
    them as on a real Wikithon. Each size is imported with importClusters.php,
    then viewed by a reader and by a curator, the page that merges a group, the
    page of a group's proposals and the result page are viewed, and one curator
    action is timed; then g1 becomes a priority, and the Wikithon's own page,
    which embeds the result, is viewed. Then the list of results, the first page
    of a list of 50 results of 1,000 proposals each, a curator's page of 500
    proposals of one group with and without close proposals in other languages
    (measure_close), and an import of a result above the page size limit. The
    table is printed, kept as bench.md in the work folder, and added to the
    summary of a GitHub Actions run.

    The views are timed once the object cache serves what they keep of a result,
    12 seconds after its import, and the first of them decides and keeps it. The
    same views are timed again with what is kept removed before each run, so
    that they decide at each view, as before they kept anything, on the same
    machine.
    """
    scale = work / "scale"
    scale.mkdir(exist_ok=True)
    largest = max(SCALE_SIZES)
    pages = scale / "pages.xml"
    pages.write_text(make_scale.pages_xml(largest), encoding="utf-8")
    imported = work / "state" / f"scale-{hashlib.sha256(pages.read_bytes()).hexdigest()[:16]}"
    if not imported.exists():
        start = time.perf_counter()
        run_maintenance(mw, "importDump", "--username-prefix=scale", str(pages))
        run_maintenance(mw, "runJobs")
        took = duration(time.perf_counter() - start)
        print(f"[bench] Imported {largest:,} synthetic proposal pages in {took}")
        imported.touch()

    rows = []
    with BenchServer(mw, work / "logs" / "bench-server.log") as base:
        anon = Session(base, timeout=BENCH_TIME_LIMIT + 60)
        curator = Session(base, timeout=BENCH_TIME_LIMIT + 60)
        curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
        general = anon.api(action="query", meta="siteinfo", siprop="general")["query"]["general"]
        # The results name the page and revision of each proposal, as one the
        # engine makes from proposals exported from this wiki does.
        pins = scale_pins(anon)
        for proposals in SCALE_SIZES:
            data = make_scale.result(proposals, pins)
            path = scale / f"clusters-{proposals}.json"
            path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            wikithon = data["wikithon"]["id"]
            start = time.perf_counter()
            run_maintenance(mw, "BenangMerah:importClusters", "--force", str(path))
            import_seconds = time.perf_counter() - start
            imported_at = time.monotonic()
            view = f"Special:BenangMerah/{wikithon}"
            if smw and proposals == SCALE_SIZES[0]:
                # Semantic MediaWiki may keep the data of imported pages for its
                # rebuild; the views only quote what it holds.
                _, _, html = anon.get("index.php", title=view, uselang="en")
                if 'class="ext-benangmerah-original"' not in html:
                    first, last = page_info(
                        anon, make_scale.page_title(1), make_scale.page_title(largest)
                    )
                    run_maintenance(
                        mw,
                        "SemanticMediaWiki:rebuildData",
                        "-s",
                        str(first["pageid"]),
                        "-e",
                        str(last["pageid"]),
                    )
                    run_maintenance(mw, "runJobs")
            settle(imported_at)
            reader = measure(anon, view)
            if smw and proposals == SCALE_SIZES[0]:
                check(
                    reader["quotes"] > 0, f"the view of {proposals} synthetic proposals quotes them"
                )
            curating = measure(curator, view)
            merging = measure(curator, view, **{"bm-merge": "g2"})
            members = measure(curator, view, **{"bm-members": "g1"})
            result_page = measure(anon, f"BenangMerah:{wikithon}")
            length = page_info(anon, f"BenangMerah:{wikithon}")[0]["length"]
            token = curator.token()
            start = time.perf_counter()
            status, _, body = curator.post(
                "api.php",
                {
                    "action": "benangmerah",
                    "format": "json",
                    "wikithon": wikithon,
                    "op": "confirm",
                    "group": "g1",
                    "token": token,
                },
            )
            action_seconds = time.perf_counter() - start
            acted = status == 200 and '"result":"Success"' in body.replace(" ", "")
            # The same views on the same machine, deciding again at each run, as
            # before the views kept which proposals are used.
            again = {
                name: measure(session, title, before=lambda: forget_decisions(work), **params)
                for name, session, title, params in (
                    ("reader", anon, view, {}),
                    ("curator", curator, view, {}),
                    ("merge", curator, view, {"bm-merge": "g2"}),
                    ("members", curator, view, {"bm-members": "g1"}),
                    ("page", anon, f"BenangMerah:{wikithon}", {}),
                )
            }
            embed = measure_embed(curator, anon, wikithon, check_it=proposals == SCALE_SIZES[0])
            rows.append(
                {
                    "proposals": proposals,
                    "groups": len(data["groups"]),
                    "unique": len(data["unique"]),
                    "stored": length,
                    "import_seconds": import_seconds,
                    "reader": reader,
                    "curator": curating,
                    "merge": merging,
                    "members": members,
                    "page": result_page,
                    "action_seconds": action_seconds if acted else None,
                    "embed": embed,
                    "again": again,
                }
            )
        listing = measure(anon, "Special:BenangMerah")
        listing["again"] = measure(
            anon, "Special:BenangMerah", before=lambda: forget_decisions(work)
        )
        large = measure_large_list(mw, work, scale, anon, pins)
        close = measure_close(mw, work, scale, curator, pins)

        over = make_scale.result(SCALE_OVER_LIMIT)
        over_page = f"BenangMerah:{over['wikithon']['id']}"
        path = scale / f"clusters-{SCALE_OVER_LIMIT}.json"
        path.write_text(json.dumps(over, ensure_ascii=False), encoding="utf-8")
        kept = page_info(anon, over_page)[0].get("lastrevid")
        answer = subprocess.run(
            ["php", "maintenance/run.php", "BenangMerah:importClusters", "--force", str(path)],
            cwd=mw,
            capture_output=True,
            text=True,
            check=False,
        )
        refused = answer.returncode != 0
        report(
            work,
            general,
            smw,
            rows,
            listing,
            large,
            close,
            over,
            "refused it" if refused else "saved anyway",
        )

        check(
            all(
                row[name]["status"] == 200 and row[name]["bytes"] < 1e6
                for row in rows
                for name in ("reader", "curator", "merge", "members", "page", "embed")
            ),
            "the reader, curator and merge views, the page of a group's proposals, the result"
            f" page and the page that embeds it answer, under 1 MB, up to {largest:,} proposals",
        )
        check(
            large["status"] == 200 and 0 < large["listed"] < LARGE_RESULTS,
            f"the first page of a list of {LARGE_RESULTS} results of {LARGE_RESULT_SIZE:,}"
            f" proposals each answers, and lists only as many as fit in {LIST_BYTES // 2**20} MiB",
            view_cell(large) + f", {large['listed']} listed",
        )
        check(
            all(view["status"] == 200 and view["bytes"] < 1e6 for view in close.values())
            and close["without"]["close"] == 0
            and close["with"]["close"] > 0,
            f"a curator's page of 500 proposals of one group of a result of {CLOSE_SIZE:,} answers,"
            " under 1 MB, as without close proposals in other languages, and with three for each,"
            " which it then shows",
            json.dumps(
                {name: f"{view_cell(view)}, {view['close']} lists" for name, view in close.items()}
            ),
        )
        check(
            refused
            and "so it was not saved" in answer.stderr
            and page_info(anon, over_page)[0].get("lastrevid") == kept,
            f"importClusters.php refuses a result of {SCALE_OVER_LIMIT:,} proposals, larger than"
            " a page of the wiki may be, says why, and saves nothing",
            answer.stderr.strip()[:300],
        )
        check_paging(mw, work, scale, base, anon, curator)
        check_action_size_limit(mw, curator, over)


def measure_embed(curator: Session, anon: Session, wikithon: str, check_it: bool) -> dict:
    """Make g1 a priority, have the Wikithon's own page embed the result, and
    measure that page as a reader sees it."""
    answer = curator.api(
        action="benangmerah",
        wikithon=wikithon,
        op="setpriority",
        group="g1",
        token=curator.token(),
    )
    if answer.get("benangmerah", {}).get("result") != "Success":
        raise SystemExit(f"FAILED: could not mark g1 of {wikithon} as a priority: {answer}")
    edit = curator.api(
        action="edit",
        title=wikithon,
        text=f"{{{{#benangmerah:{wikithon}}}}}",
        summary="Smoke test: embed the result",
        token=curator.token(),
    )
    if edit.get("edit", {}).get("result") != "Success":
        raise SystemExit(f"FAILED: could not embed the result of {wikithon}: {edit}")
    if check_it:
        _, _, html = anon.get("index.php", title=wikithon, uselang="en")
        check(
            len(embed_facts(html)) == 1,
            f"{wikithon}, which embeds its result, lists its one priority group",
        )
    return measure(anon, wikithon)


def scale_pins(session: Session) -> dict[str, dict[str, int]]:
    """The page and the latest revision of each synthetic proposal page, by title."""
    namespace = page_info(session, make_scale.page_title(1))[0]["ns"]
    prefix = make_scale.PAGE_PREFIX.split(":", 1)[1]
    params = {
        "action": "query",
        "generator": "allpages",
        "gapnamespace": str(namespace),
        "gapprefix": prefix,
        "gaplimit": "max",
        "prop": "info",
    }
    pins: dict[str, dict[str, int]] = {}
    while True:
        answer = session.api(**params)
        for page in answer.get("query", {}).get("pages", []):
            pins[page["title"].replace(" ", "_")] = {
                "page_id": int(page["pageid"]),
                "revision_id": int(page["lastrevid"]),
            }
        if "continue" not in answer:
            return pins
        params.update(answer["continue"])


def measure_close(mw: Path, work: Path, scale: Path, curator: Session, pins: dict) -> dict:
    """Time a curator's page of the first 500 proposals of a group, under each of
    which the page lists the close proposals in other languages that the result
    gives (#356). The result places CLOSE_SIZE proposals and puts every grouped
    one in that group; it names each proposal's page and revision, as a result
    made from an export does. It is imported without close proposals, then again
    with three for each proposal it places, spread over the whole result, the
    most the page can show and look up. Each is timed once the object cache
    serves what the views keep, and again with that removed before each run."""
    views = {}
    for name, neighbours in (("without", False), ("with", True)):
        data = make_scale.one_group(CLOSE_SIZE, pins, neighbours=neighbours)
        path = scale / f"clusters-{CLOSE_SIZE}-one-group-{name}-close.json"
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        run_maintenance(mw, "BenangMerah:importClusters", "--force", str(path))
        settle(time.monotonic())
        title = f"Special:BenangMerah/{data['wikithon']['id']}"
        view = measure(curator, title, **{"bm-members": "g1"})
        view["again"] = measure(
            curator, title, before=lambda: forget_decisions(work), **{"bm-members": "g1"}
        )
        view["members"] = data["groups"][0]["size"]
        views[name] = view
    return views


def measure_large_list(
    mw: Path, work: Path, scale: Path, anon: Session, pins: dict[str, dict[str, int]]
) -> dict:
    """Import LARGE_RESULTS results of LARGE_RESULT_SIZE proposals each, whose
    Wikithons sort first, and measure the first page of the list of results,
    with what the views keep and deciding again."""
    results = []
    for number in range(1, LARGE_RESULTS + 1):
        entry = make_scale.result(LARGE_RESULT_SIZE, pins)
        entry["wikithon"]["id"] = f"{LARGE_PREFIX}{number:02d}"
        results.append((f"BenangMerah:{entry['wikithon']['id']}", entry))
    dump = scale / "large-results.xml"
    dump.write_text(result_dump(results, "Smoke test: one of many large results"), encoding="utf-8")
    run_maintenance(mw, "importDump", "--username-prefix=smoke", str(dump))
    run_maintenance(mw, "runJobs")
    dump.unlink()
    settle(time.monotonic())
    large = measure(anon, "Special:BenangMerah")
    large["again"] = measure(anon, "Special:BenangMerah", before=lambda: forget_decisions(work))
    return large


def report(
    work: Path,
    general: dict,
    smw: bool,
    rows: list[dict],
    listing: dict,
    large: dict,
    close: dict,
    over: dict,
    outcome: str,
) -> None:
    """Print the measurements as a table, keep it as bench.md and bench.json in
    the work folder, and add it to the summary of a GitHub Actions run."""
    lines = [
        f"### Scale: {general['generator']}, PHP {general['phpversion']}"
        + (", Semantic MediaWiki" if smw else ", no Semantic MediaWiki"),
        "",
        (
            "| Proposals | Groups | Unique voices | Stored result | Import | Reader view "
            "| Curator view | Merge page | Group page | Result page view | Curator action "
            "| Embed |"
        ),
        "|---:|---:|---:|---:|---:|---|---|---|---|---|---:|---|",
    ]
    for row in rows:
        action = duration(row["action_seconds"]) if row["action_seconds"] is not None else "failed"
        lines.append(
            f"| {row['proposals']:,} | {row['groups']:,} | {row['unique']:,} "
            f"| {amount(row['stored'])} | {duration(row['import_seconds'])} "
            f"| {view_cell(row['reader'])} | {view_cell(row['curator'])} "
            f"| {view_cell(row['merge'])} | {view_cell(row['members'])} "
            f"| {view_cell(row['page'])} | {action} | {view_cell(row['embed'])} |"
        )
    views = ("reader", "curator", "merge", "members", "page", "embed")
    lines += [
        "",
        "The first of the three runs of each view:",
        "",
        "| Proposals | Reader view | Curator view | Merge page | Group page | Result page view "
        "| Embed |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f"| {row['proposals']:,} | "
            + " | ".join(duration(row[name]["first"]) for name in views)
            + " |"
        )
    again = ("reader", "curator", "merge", "members", "page")
    lines += [
        "",
        "The same views deciding again at each run, with what the views keep removed before"
        " it, as before they kept it:",
        "",
        "| Proposals | Reader view | Curator view | Merge page | Group page | Result page view |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f"| {row['proposals']:,} | "
            + " | ".join(duration(row["again"][name]["seconds"]) for name in again)
            + " |"
        )
    lines += [
        "",
        f"List of results (Special:BenangMerah): {view_cell(listing)}, first run"
        f" {duration(listing['first'])}, deciding again {duration(listing['again']['seconds'])}.",
        (
            f"First page of a list of {LARGE_RESULTS} results of {LARGE_RESULT_SIZE:,}"
            f" proposals each: {view_cell(large)}, first run {duration(large['first'])},"
            f" deciding again {duration(large['again']['seconds'])},"
            f" {large['listed']} results on the page."
        ),
        (
            f"A curator's page of the first 500 of the {close['without']['members']:,} proposals"
            f" in one group of a result of {CLOSE_SIZE:,}: {view_cell(close['without'])} without"
            f" close proposals in other languages, first run {duration(close['without']['first'])},"
            f" deciding again {duration(close['without']['again']['seconds'])}; with three for each"
            f" proposal of the result, {view_cell(close['with'])}, first run"
            f" {duration(close['with']['first'])}, deciding again"
            f" {duration(close['with']['again']['seconds'])}, with {close['with']['close']}"
            " lists of them on the page."
        ),
        (
            f"A result of {SCALE_OVER_LIMIT:,} proposals ({amount(stored(over))}, above the "
            f"default limit of 2 MiB): importClusters.php {outcome}."
        ),
        "",
    ]
    table = "\n".join(lines)
    print(table)
    (work / "bench.md").write_text(table, encoding="utf-8")
    (work / "bench.json").write_text(
        json.dumps(
            {
                "rows": rows,
                "list": listing,
                "large_list": large,
                "close": close,
                "over_limit": outcome,
            },
            indent=1,
        ),
        encoding="utf-8",
    )
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as out:
            out.write(table + "\n")


def check_paging(
    mw: Path, work: Path, scale: Path, base: str, anon: Session, curator: Session
) -> None:
    """Long lists come a page at a time, and each page says what it shows: the
    groups, the unique voices and the flagged proposals of a result (which only
    curators with the consent right see), the table of groups on the result page, the
    proposals of a
    group, and the list of results, by the results its reader may read."""
    data = make_scale.result(1000)
    groups, unique, flags = len(data["groups"]), len(data["unique"]), len(data["flags"])
    view = f"Special:BenangMerah/{data['wikithon']['id']}"
    _, _, html = anon.get("index.php", title=view, uselang="en")
    check(
        shown_groups(html) == [f"g{n}" for n in range(1, 51)]
        and f"Showing groups 1 to 50 of {groups}." in html
        and f"Showing unique voices 1 to 50 of {unique}." in html,
        f"a result with {groups} groups and {unique} unique voices shows 50 of each, and says so",
    )
    _, _, page = follow(anon, base, link(html, "Next 50 groups"))
    check(
        shown_groups(page) == [f"g{n}" for n in range(51, 101)]
        and f"Showing groups 51 to 100 of {groups}." in page
        and f"Showing unique voices 1 to 50 of {unique}." in page
        and link(page, "Previous 50 groups") is not None,
        "Next 50 groups shows groups 51 to 100, and the unique voices stay where they were",
    )
    _, _, page = follow(anon, base, link(html, "Next 50 unique voices"))
    check(
        f"Showing unique voices 51 to 100 of {unique}." in page
        and '<ol class="ext-benangmerah-excerpts" start="51">' in page
        and shown_groups(page) == [f"g{n}" for n in range(1, 51)],
        "Next 50 unique voices shows the next 50, numbered on from 51",
    )
    last = groups - (groups - 1) % 50
    _, _, page = anon.get("index.php", title=view, uselang="en", **{"bm-groups": "100000"})
    check(
        shown_groups(page) == [f"g{n}" for n in range(last, groups + 1)]
        and f"Showing groups {last} to {groups} of {groups}." in page
        and re.search(r">Next [^<]*groups?</a>", page) is None,
        "an offset past the end shows the last page of groups, with no link to a next one",
    )
    _, _, page = anon.get("index.php", title=view, uselang="en", **{"bm-group": "g120"})
    check(
        "g120" in shown_groups(page) and f"Showing groups 101 to 150 of {groups}." in page,
        "a link to group g120 opens the page of groups that holds it",
    )

    # The flagged proposals, which only curators with the consent right see, and the table
    # of groups on the result page.
    check(
        flag_rows(html) == 0 and "Showing flagged proposals" not in html,
        "a reader gets no list of flagged proposals, and no page of one",
    )
    _, _, html = curator.get("index.php", title=view, uselang="en")
    check(
        flag_rows(html) == 50 and f"Showing flagged proposals 1 to 50 of {flags}." in html,
        f"a result with {flags} flagged proposals lists 50 of them to a curator, and says so",
    )
    _, _, page = follow(curator, base, link(html, "Next 50 flagged proposals"))
    check(
        flag_rows(page) == 50
        and f"Showing flagged proposals 51 to 100 of {flags}." in page
        and f"Showing groups 1 to 50 of {groups}." in page
        and f"Showing unique voices 1 to 50 of {unique}." in page
        and link(page, "Previous 50 flagged proposals") is not None,
        "Next 50 flagged proposals shows 51 to 100, and the groups and unique voices stay"
        " where they were",
    )
    _, _, page = follow(curator, base, link(html, "Next 50 groups"))
    _, _, page = follow(curator, base, link(page, "Next 50 flagged proposals"))
    check(
        f"Showing flagged proposals 51 to 100 of {flags}." in page
        and shown_groups(page) == [f"g{n}" for n in range(51, 101)],
        "the flagged proposals move on from the second page of groups, which stays",
    )
    _, _, page = anon.get("index.php", title=f"BenangMerah:{data['wikithon']['id']}", uselang="en")
    _, _, more = follow(anon, base, link(page, "Next 50 groups"))
    check(
        re.findall(r"<tr><td>(g\d+)</td>", page) == [f"g{n}" for n in range(1, 51)]
        and page.count(f"Showing groups 1 to 50 of {groups}.") == 2
        and shown_groups(more) == [f"g{n}" for n in range(51, 101)]
        and f"Showing groups 51 to 100 of {groups}." in more,
        f"the table on the result page lists the first 50 of {groups} groups, says so above"
        " and below it, and links to the next 50 on Special:BenangMerah",
    )

    # A group too long to list in full on the result view.
    one = make_scale.one_group(1000)
    size = one["groups"][0]["size"]
    path = scale / "clusters-1000-one-group.json"
    path.write_text(json.dumps(one, ensure_ascii=False), encoding="utf-8")
    run_maintenance(mw, "BenangMerah:importClusters", "--force", str(path))
    _, _, html = anon.get(
        "index.php", title=f"Special:BenangMerah/{one['wikithon']['id']}", uselang="en"
    )
    card = section(html, "g1")
    _, _, page = follow(anon, base, link(card, f"All {size} proposals of group g1"))
    check(
        f"Showing proposals 1 to 50 of {size} in this group." in card
        and f"Proposals in group g1 of {one['wikithon']['id'].replace('_', ' ')}" in page
        and f"Showing proposals 1 to 500 of {size} in this group." in page
        and member_count(page) == 500,
        f"a group of {size} proposals lists 50 on the result view, and links to a page"
        " that lists 500 at a time",
    )
    _, _, page = follow(anon, base, link(page, f"Next {size - 500} proposals"))
    check(
        f"Showing proposals 501 to {size} of {size} in this group." in page
        and 'start="501"' in page
        and member_count(page) == size - 500,
        f"the next page lists proposals 501 to {size}, numbered on",
    )

    # More results than the list shows at a time.
    small = make_scale.result(3)
    results = []
    for number in range(1, 51):
        entry = json.loads(json.dumps(small))
        entry["wikithon"]["id"] = f"{make_scale.WIKITHON_PREFIX}daftar_{number:02d}"
        results.append((f"BenangMerah:{entry['wikithon']['id']}", entry))
    dump = scale / "results.xml"
    dump.write_text(result_dump(results, "Smoke test: one of many results"), encoding="utf-8")
    run_maintenance(mw, "importDump", "--username-prefix=smoke", str(dump))
    pages = list_pages(anon, base)
    total = pages[0]["total"] if pages else 0
    check(
        len(pages) > 1
        and all(page["total"] == total for page in pages)
        and [page["first"] for page in pages] == [1] + [page["last"] + 1 for page in pages[:-1]]
        and pages[-1]["last"] == total
        and all(0 < page["rows"] <= 50 for page in pages)
        and all(page["rows"] == page["last"] - page["first"] + 1 for page in pages)
        and all(page["previous"] for page in pages[1:]),
        f"the list of {total} results shows 50 at a time at most, each page saying which,"
        " with links to the pages before and after",
        json.dumps(pages),
    )

    # A wiki can keep results from some readers, as an extension such as Lockdown
    # does: three of the large results that fill the first page, and two small ones.
    # A reader's list then pages through the others only, so its first page lists as
    # many as fit in 2 MiB, as a curator's does, and every page says which it shows.
    hidden = [f"BenangMerah:{LARGE_PREFIX}{number:02d}" for number in (1, 2, 3)] + [
        f"BenangMerah:{make_scale.WIKITHON_PREFIX}daftar_{number:02d}" for number in (1, 2)
    ]
    other_settings(work, {"BenangMerahDevHidden": hidden})
    try:
        everyone = list_pages(curator, base)
        readers = list_pages(anon, base)
    finally:
        other_settings(work, None)
    check(
        bool(everyone)
        and bool(readers)
        and everyone[0]["total"] == total
        and all(page["total"] == total - len(hidden) for page in readers)
        and [page["first"] for page in readers] == [1] + [page["last"] + 1 for page in readers[:-1]]
        and readers[-1]["last"] == total - len(hidden)
        and all(page["rows"] == page["last"] - page["first"] + 1 for page in readers)
        and readers[0]["rows"] == everyone[0]["rows"],
        f"with {len(hidden)} of the {total} results kept from readers, a reader's list pages"
        f" through the other {total - len(hidden)} only, each page saying which, and its"
        " first page lists as many as a curator's",
        json.dumps({"curator": everyone, "reader": readers}),
    )


def list_pages(session: Session, base: str) -> list[dict]:
    """Every page of the list of results, from the first, as its links to the
    next page lead: which results each says it shows, of how many, how many rows
    it has, and whether it links to the page before."""
    pages: list[dict] = []
    _, _, html = session.get("index.php", title="Special:BenangMerah", uselang="en")
    while html and len(pages) < 100:
        found = re.search(r"Showing results? ([\d,]+) to ([\d,]+) of ([\d,]+)\.", html)
        numbers = [int(n.replace(",", "")) for n in found.groups()] if found else [0, 0, 0]
        first, last, total = numbers
        pages.append(
            {
                "first": first,
                "last": last,
                "total": total,
                "rows": html.count('class="ext-benangmerah-list-name"'),
                "previous": re.search(r">Previous (?:[\d,]+ results|result)</a>", html) is not None,
            }
        )
        found = re.search(r'<a href="([^"]*)"[^>]*>Next (?:[\d,]+ results|result)</a>', html)
        if not found:
            break
        _, _, html = follow(session, base, unescape(found.group(1)))
    return pages


def check_action_size_limit(mw: Path, curator: Session, over: dict) -> None:
    """A curator action on a result larger than a page of the wiki may be saves
    nothing, and says why. Such a page can only come from outside the
    extension: edit.php, for one, does not check the limit."""
    wikithon = over["wikithon"]["id"]
    title = f"BenangMerah:{wikithon}"
    subprocess.run(
        ["php", "maintenance/run.php", "edit", "--summary", "Smoke test: above the limit", title],
        cwd=mw,
        input=json.dumps(over, ensure_ascii=False, indent="\t"),
        capture_output=True,
        text=True,
        check=True,
    )
    saved = page_info(curator, title)[0]
    answer = curator.api(
        action="benangmerah", wikithon=wikithon, op="confirm", group="g1", token=curator.token()
    )
    codes = [error["code"] for error in answer.get("errors", [])]
    check(
        saved.get("length", 0) > 2 * 1024 * 1024
        and "benangmerah-error-toolarge" in codes
        and page_info(curator, title)[0].get("lastrevid") == saved.get("lastrevid"),
        "a curator action on a result larger than a page may be saves nothing, and says why",
        json.dumps(answer)[:300],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--base", required=True, help="Base URL of the wiki, such as http://127.0.0.1:8080"
    )
    parser.add_argument("--mw", required=True, type=Path, help="MediaWiki folder")
    parser.add_argument("--root", required=True, type=Path, help="Repository root")
    parser.add_argument("--work", required=True, type=Path, help="The work folder of the wiki")
    smw = parser.add_mutually_exclusive_group(required=True)
    smw.add_argument(
        "--with-smw",
        dest="smw",
        action="store_true",
        help="the wiki has Semantic MediaWiki: check the export",
    )
    smw.add_argument(
        "--without-smw",
        dest="smw",
        action="store_false",
        help="it has not: check that the export says it needs it",
    )
    args = parser.parse_args()
    credentials = dict(
        line.split("=", 1)
        for line in (args.work / "credentials.env").read_text().splitlines()
        if "=" in line
    )

    check_extensions(Session(args.base), args.smw)
    curator = Session(args.base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    check_reader_views(Session(args.base), curator, args.smw)
    check_help_links(Session(args.base), curator)
    check_scroll_boxes(Session(args.base))
    check_pointers_only(args.base, args.mw, args.root, args.work, credentials)
    check_curation(args.base, args.mw, credentials)
    check_script_labels(args.base, credentials)
    check_merge(args.base, args.root, args.work, credentials)
    check_unreadable_pages(args.base, args.mw, args.root, args.work, credentials)
    check_moves(args.base, args.mw, args.root, args.work, credentials)
    check_two_curators(args.base, args.mw, args.work, credentials)
    check_wikitext_in_ids(args.base, credentials)
    check_regrouping(args.base, args.mw, args.work, credentials)
    check_saved_meanwhile(args.base, args.mw, args.work, credentials)
    check_carry_over(args.base, args.mw, args.work, credentials)
    check_read_only(args.base, args.mw, args.root, args.work, credentials)
    check_empty_results(args.base, args.mw, args.root, args.work, credentials, args.smw)
    check_withdrawal(args.base, args.mw, args.root, args.work, credentials, args.smw)
    if args.smw:
        check_export(args.mw, args.root, args.work)
    else:
        check_export_needs_smw(args.mw)
    check_consent(args.base, args.mw, args.root, args.work, credentials, args.smw)
    check_answers(args.base, args.mw, args.root, args.work, credentials, args.smw)
    check_answer_script(args.base, args.mw, args.work, credentials)
    check_guardian(args.base, args.mw, args.root, args.work, credentials, args.smw)
    check_consent_limit(args.base, args.mw, args.work, credentials)
    check_rights_apart(args.base, args.mw, args.work, credentials)
    check_proposal_pages(args.base, args.mw, args.root, args.work, credentials, args.smw)
    check_reviewed(args.base, args.mw, args.root, args.work, credentials, args.smw)
    check_pinned(args.base, args.mw, args.root, args.work, credentials, args.smw)
    check_direction_controls(args.base, args.mw, args.root, args.work, credentials, args.smw)
    check_borderline(args.base, args.mw, args.root, args.work, credentials)
    check_chance(args.base, args.mw, args.work, credentials)
    check_unchecked_duplicates(args.base, args.mw, args.work, credentials)
    check_screening_reasons(args.base, args.mw, args.root, args.work, credentials)
    check_reading_box(args.base, args.mw, args.root, args.work, credentials, args.smw)
    bench_scale(args.mw, args.work, credentials, args.smw)
    check_notices(args.mw, args.work)
    print(f"All {checks} checks passed.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.stderr.write(error.stdout + error.stderr)
        command = " ".join(error.cmd)
        raise SystemExit(f"FAILED: {command} exited with {error.returncode}") from None
