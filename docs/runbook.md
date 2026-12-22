# Running Benang Merah on a wiki

[Bahasa Indonesia](runbook.id.md)

This guide is for the wiki's own team: the people who look after the wiki's server, developers or not. It covers installing Benang Merah, the first grouping round, rounds during a Wikithon, what each message means, updating, and removing everything again.

A grouping round has three steps:

1. **Export.** The proposals of one Wikithon are taken from the wiki, only those that may be used (see [Privacy](../mediawiki/README.md#privacy)), together with the Wikithon's question.
2. **Grouping.** The Benang Merah engine suggests groups of proposals that may share an idea, on this server, with no outside service. Curators do the rest on the wiki.
3. **Saving.** The result is saved on the wiki as the page `BenangMerah:<Wikithon name>`. Curators then review it on `Special:BenangMerah`, where they confirm, name and merge groups, and move proposals into a group, out of one, or into a new one.

One command, `round.sh`, runs all three. It stops at the first step that fails and says why, never saves half a result, refuses to run twice at once, and keeps a short log of what it did. A round's files hold the words of the proposals' writers, so only the user who runs it can read them, and they are deleted as soon as the round ends, whether it succeeded or not.

- [What you need](#what-you-need)
- [Install](#install)
- [The Wikithon's question](#the-wikithons-question)
- [The guardian's record](#the-guardians-record)
- [The first round](#the-first-round)
- [During a Wikithon](#during-a-wikithon)
- [What each message means](#what-each-message-means)
- [Updating](#updating)
- [Removing everything](#removing-everything)

## What you need

- The Linux server the wiki runs on, and an account that may use `sudo` there.
- MediaWiki 1.43 with Semantic MediaWiki. The export reads proposals through Semantic MediaWiki, which does not support MediaWiki 1.47 yet; on 1.47 a round stops at step 1 ([tested versions](../mediawiki/README.md#tested-versions)).
- PHP for the command line, the same one that runs the wiki's maintenance scripts.
- The commands `flock` and `timeout`, from util-linux and GNU coreutils, which Debian, Ubuntu and most other Linux systems always have.
- About 1 GB of free memory while the engine runs, and disk space for the engine's model (135 MB) and its Python environment ([measured figures](compatibility.md#the-smallest-server-for-the-engine)).
- Internet once, while installing: for the code, uv, the engine's Python packages and its model. After that a round uses no network at all.
- To check the release you install: the GitHub CLI, `gh`, logged in to a GitHub account, any account, on this server or on a computer of your own ([install step 1](#1-get-a-release-and-check-it)).

The examples in this guide use these places. If your server differs, change them in every command and in the settings:

| What | Example in this guide |
|---|---|
| The Benang Merah code | `/opt/benang-merah` |
| The MediaWiki folder, which holds `LocalSettings.php` | `/var/www/mediawiki` |
| The web server's user, which runs the rounds | `www-data` (Debian and Ubuntu) |
| The round's settings | `/etc/benang-merah/round.conf` |
| The work folder: log, model, a round's files | `/var/lib/benang-merah` |
| The Wikithon to group | `Wikithon:Sampah_Upacara` |

Always run rounds as the web server's user (`sudo -u www-data ...`), like the wiki's other maintenance scripts. That way the wiki's cache and log files keep their owner, and the model that was downloaded stays readable for the next round.

## Install

### 1. Get a release, and check it

A wiki where young people write runs a release, never whatever was merged into main last: a release stays as it is, its notes say what changed, and it can be checked. The [releases](https://github.com/raulilma/benang-merah/releases) are listed newest first. These commands find the newest one and get its code:

```sh
VERSION=$(curl -fsSLI -o /dev/null -w '%{url_effective}' https://github.com/raulilma/benang-merah/releases/latest)
VERSION=${VERSION##*/v}
echo "$VERSION"
sudo mkdir /opt/benang-merah
sudo chown "$USER" /opt/benang-merah
git clone --branch "v$VERSION" https://github.com/raulilma/benang-merah.git /opt/benang-merah
COMMIT=$(git -C /opt/benang-merah rev-parse HEAD)
echo "$COMMIT"
```

The first `echo` prints the number of the release, such as `0.3.1`, and the second the commit your copy holds. Git says the copy is in "detached HEAD" state, which is as it should be for a release.

Check the copy before anything in it runs. GitHub built the files of each release from its tag and signed a record of the commit they were built from, the build provenance attestation that [CHANGELOG.md](../CHANGELOG.md) describes. When that record names the commit your copy holds, your copy is exactly the code of the release: nothing changed it on the way, and nobody has moved the tag since.

```sh
curl -fsSLO "https://github.com/raulilma/benang-merah/releases/download/v$VERSION/BenangMerah-$VERSION.tar.gz"
gh attestation verify "BenangMerah-$VERSION.tar.gz" --repo raulilma/benang-merah \
  --signer-workflow raulilma/benang-merah/.github/workflows/release.yml \
  --source-ref "refs/tags/v$VERSION" --source-digest "$COMMIT"
rm "BenangMerah-$VERSION.tar.gz"
```

`gh` has to be logged in to a GitHub account, any account ([how to install it](https://github.com/cli/cli#installation)). To keep a GitHub login off the wiki server, run these three commands on a computer of your own instead, after setting `VERSION` and `COMMIT` there to the two values printed above. The check passes when it prints `Verification succeeded!`. Anything else, such as `Policy verification failed`, means your copy is not that release: do not install it, delete `/opt/benang-merah`, and report it as [SECURITY.md](../SECURITY.md) says.

This guide describes the code on main, which can be ahead of the newest release. When a step does not match your copy, follow the guide inside it, `/opt/benang-merah/docs/runbook.md`, which describes the code it holds.

### 2. Install the extension on the wiki

```sh
sudo ln -s /opt/benang-merah/mediawiki/BenangMerah /var/www/mediawiki/extensions/BenangMerah
```

Then add this line at the end of `/var/www/mediawiki/LocalSettings.php`:

```php
wfLoadExtension( 'BenangMerah' );
```

Before the first export, also set in `LocalSettings.php` which namespaces hold proposals, which properties hold each field of a proposal, the consent mode, and who needs a [guardian's record](#the-guardians-record). The [extension's README](../mediawiki/README.md#configuration) explains all of it, with the [Privacy](../mediawiki/README.md#privacy) section, which comes first.

Then run `update.php`, which makes the extension's three tables: one where Benang Merah records what each new revision of a proposal answers as it is saved, one for what the engine's screening found, which only those with the right `benangmerah-consent` see, and one that tells the reading box which results name a proposal. Then record the answers of the revisions saved before, once, before anyone changes the response template:

```sh
cd /var/www/mediawiki
sudo -u www-data php maintenance/run.php update --quick
sudo -u www-data php maintenance/run.php BenangMerah:recordConsentAnswers
```

The second command reads each older revision of the proposal pages with the templates as they are now and keeps its answer, so that a later change to a template cannot change it. It skips any revision saved after the first command, whose answer was recorded as it was saved, or counts as unreadable. On a wiki without proposals yet it has nothing to do.

After an XML import of proposals, or once `$wgBenangMerahProposalNamespaces` gains a namespace that already holds them, name those pages, one title per line in a file, right away and before anyone changes a template: `sudo -u www-data php maintenance/run.php BenangMerah:recordConsentAnswers --pages titles.txt`. It warns that their answers come from the templates as they are now.

### 3. Install the engine

The engine is installed with uv. Install uv as its [installation guide](https://docs.astral.sh/uv/getting-started/installation/) says, for example with:

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then, in the engine's folder:

```sh
cd /opt/benang-merah/engine
UV_PYTHON_INSTALL_DIR=/opt/benang-merah/python uv sync --locked --no-dev --python 3.13
```

This downloads the Python packages the engine needs, once, for Python 3.13, the newest version the engine's tests run on. `--no-dev` leaves out the tools for working on the engine's own code, its tests, linter and type checker, which a wiki does not need: they take 95 to 109 MB. When the server has no Python 3.13, uv downloads it as well, into `/opt/benang-merah/python`, so that the `www-data` user can use it too. Keep `--python 3.13`: left to choose, uv downloads the newest Python, which on 22 December 2026 was 3.15, and the engine's ONNX Runtime has no package for it yet, so the install stops. Updates keep the Python the environment already has. To check:

```sh
/opt/benang-merah/engine/.venv/bin/benang-merah --version
```

### 4. Write the settings

```sh
sudo mkdir /etc/benang-merah
sudo cp /opt/benang-merah/mediawiki/round/round.conf.example /etc/benang-merah/round.conf
sudo nano /etc/benang-merah/round.conf
```

One setting per line, written `NAME=value`. Lines that start with `#` are notes. Folders and files are written as full paths, starting with `/`. The file is only read, never run.

| Setting | What it holds |
|---|---|
| `WIKI` | The MediaWiki folder, which holds `LocalSettings.php`. Required. |
| `WIKITHON` | The title of the Wikithon's page, such as `Wikithon:Sampah_Upacara`. Required. |
| `WORK` | The work folder: the round's log (`round.log`), the engine's model, and a round's files while it runs. Required. |
| `ENGINE` | The engine program, `/opt/benang-merah/engine/.venv/bin/benang-merah`. |
| `OFFLINE` | `yes`: a round never uses the network, so the model must be downloaded already (step 6). `no`: when the model is missing, the first round downloads it. |
| `QUESTION` | Optional. A question file written by hand, used instead of the one the export writes (see [The Wikithon's question](#the-wikithons-question)). |
| `DICTIONARY`, `NEEDS_CARE` | Optional. The community's word list for reading aids and keywords, and its list of words that need care ([the engine's README](../engine/README.md#group-proposals)). |
| `SAVE_AS` | Optional. The wiki user that saves the result. Default: `Maintenance script`. |
| `TIME_LIMIT` | Optional. How long each step of a round may run before it is stopped, and the round with it: seconds, or minutes or hours with `m` or `h`, such as `45m`. Default: `1h`. The first download of the model counts towards the grouping step. |
| `PHP`, `MODEL`, `MODELS` | Optional. The PHP program (default `php`), the engine's model (default `e5-small`; `e5-small-fp32` gives the same groups on any machine, for a larger download and more memory, see [where the engine runs](compatibility.md#6-where-the-engine-runs)) and the folder of its files (default `models` in `WORK`). |

### 5. Make the work folder

```sh
sudo mkdir /var/lib/benang-merah
sudo chown www-data:www-data /var/lib/benang-merah
sudo chmod 700 /var/lib/benang-merah
```

### 6. Download the model, once

```sh
sudo -u www-data sh /opt/benang-merah/mediawiki/round/round.sh --fetch-model
```

The default model takes 135 MB and is checked against its SHA-256 once downloaded. A server without internet can use a copy from another machine: download it there with `BENANG_MERAH_CACHE=./models benang-merah models --fetch e5-small`, copy the folder this makes, `models/Xenova--multilingual-e5-small`, into `/var/lib/benang-merah/models/` on the server, and make `www-data` its owner (the same folder also holds `e5-small-fp32` if you fetch it too) ([network once, or an offline copy](compatibility.md#8-network-once-or-an-offline-copy)).

Once the model is there, keep `OFFLINE=yes`. Then a round never uses the network, even when the model is damaged or deleted: the round stops and says so.

### 7. Check everything

```sh
sudo -u www-data sh /opt/benang-merah/mediawiki/round/round.sh --check
```

`--check` only checks, without running a round: the settings, PHP, the wiki's folder, the engine, the model and the work folder. It names every problem it finds at once. When all is ready, its last line is `Everything a round needs is in place.`

The commands in this guide leave out `--config`, because `round.sh` reads `/etc/benang-merah/round.conf` unless told otherwise. Settings elsewhere are named with `--config /path/to/round.conf`.

## The Wikithon's question

The engine needs to know the Wikithon's question, in each language it was asked in, so that the result can show it. The export writes it by itself from the Wikithon's page, when that page stores its question as Semantic MediaWiki properties. By default these are `Wikithon question id`, `Wikithon question ban` and `Wikithon question en`. For example, on the page `Wikithon:Sampah_Upacara`:

```
{{#set:Wikithon question id=Bagaimana sampah upacara bisa dikurangi?
|Wikithon question en=How can ceremony waste be reduced?
}}
```

Create the property pages too, such as `Property:Wikithon question id`, holding `[[Has type::Text]]`. When a Wikithon uses another language, such as Javanese, or the Wikithon template already stores the question in a property with another name, name it in `LocalSettings.php`:

```php
$wgBenangMerahFieldMap = [
	'question' => [ 'jv' => 'Wikithon question jv' ],
];
```

When the Wikithon's page does not store its question, a round still runs: the export warns, and the result shows no question. Otherwise, write the question file yourself and name it in the settings, `QUESTION=/etc/benang-merah/wikithon.json`. A file written by hand always wins over the one the export writes:

```json
{
  "id": "Wikithon:Sampah_Upacara",
  "question": {
    "id": "Bagaimana sampah upacara bisa dikurangi?",
    "en": "How can ceremony waste be reduced?"
  }
}
```

`id` must be exactly the title of the Wikithon's page, with underscores for spaces, as the export writes it.

## The guardian's record

Many writers in a Wikithon are under 18. For them, the writer's own yes is not enough: a parent or guardian has to agree too, and a curator with the right `benangmerah-consent` records that on `Special:BenangMerahConsent`. Benang Merah only records that a guardian agreed. What a guardian is asked, and how, is for the host and the youth panel to write; the signed forms, or whatever the host's own process keeps, stay outside the wiki.

Choose with the host which proposals need the record, with `$wgBenangMerahGuardianRecord` in `LocalSettings.php`:

- `'under18'`, the default: each proposal whose page ever gave an age band under 18, or none. With `$wgBenangMerahAgeBandProperty` unset, as by default, that is every proposal.
- `'all'`: every proposal. Choose it for a Wikithon of school pupils.
- `'none'`: no proposal. Choose it only for a Wikithon where every writer is 18 or over, or when the host's own process has every guardian's agreement before anyone writes.

**Keep the age off the wiki.** An age band in the form is public: anyone can read it in the page's text, its history, Semantic MediaWiki's queries and the API. For any Wikithon open to school pupils, keep it off the pages: leave `$wgBenangMerahAgeBandProperty` unset, as by default, and take each writer's age from the host's own registration. Every proposal then waits for one of two curator records: that a parent or guardian agreed, or that the writer is 18 or over. That is on purpose: nothing is used on a guess. Where a band stays on the page, name its property in `$wgBenangMerahAgeBandProperty` (Semantic MediaWiki reads it) and ask only "under 18" or "18 or over". Even then, a band counts only where the page's author gave 18 or over in every revision: one under 18, or none, in any revision, an edit by someone else included, keeps the proposal waiting until a curator records it.

**Recording it.** On `Special:BenangMerahConsent`, a curator chooses "A parent or guardian agreed, outside the wiki", or "The writer is 18 or over, as the host's own registration shows", gives the proposal's page, or several, one per line (up to 100 at once, as for a class whose forms came back together), and a reason that says where the agreement or the registration is kept, without names, contact details or ages. Each page gets an entry of its own in the consent log, with who recorded it and when. A title that names no page the curator may read is skipped, and the page says so. When a guardian takes the agreement back, or a record of 18 or over was wrong, record "The parent's or guardian's agreement, or the record that the writer is 18 or over, was withdrawn": the proposal is left out from the next view and the next export, whatever the setting or an age band says, until a curator records one of the two again. `exportResponses.php --verbose` lists the proposals still waiting, as "no parent's or guardian's agreement recorded" or "parent's or guardian's agreement withdrawn".

**What still waits.** Under the form, the same page lists, for the Wikithon the curator chooses, the proposals that wait only for one of the two records: their consent already counts, so a record is all they need. The list gives titles only, 100 at a time. Tick the proposals whose agreement came back, put them in the form with the button under the list, choose the record and give the reason. A proposal whose record was withdrawn is marked, and goes in the form only when it is ticked, since a guardian may have said no. The list needs Semantic MediaWiki, as the export does.

## The first round

Before the first round with real proposals, go through [Before real proposals](before-real-data.md) with the host: the decisions for the host and the youth panel, the safe settings, what to protect and how to run rounds.

1. **A dry run.** The round runs as usual, but step 3 only checks the result:

   ```sh
   sudo -u www-data sh /opt/benang-merah/mediawiki/round/round.sh --dry-run
   ```

   Read its report. `Exported responses` is the number of proposals exported, and `Left out` (`Tidak diekspor` on an Indonesian wiki) the number left out, with the reasons, such as no consent. The engine's line says how many groups it made. The last line is `Done. This was a dry run, so nothing was saved on the wiki.`

2. **A real round.**

   ```sh
   sudo -u www-data sh /opt/benang-merah/mediawiki/round/round.sh
   ```

   The last line is `Done. The result is on the wiki, on the page BenangMerah:Wikithon:Sampah_Upacara.`

3. **See the result on the wiki**, on `Special:BenangMerah/Wikithon:Sampah_Upacara`.

4. **Read the log** at any time:

   ```sh
   sudo tail -n 40 /var/lib/benang-merah/round.log
   ```

   The log keeps its last 1,000 lines: the time and output of each step, and no proposal's words.

## During a Wikithon

While young people are still writing proposals, a round can run every night, so that curators always see a fresh grouping.

### Every night, with systemd

```sh
sudo cp /opt/benang-merah/mediawiki/round/benang-merah-round.service /opt/benang-merah/mediawiki/round/benang-merah-round.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now benang-merah-round.timer
```

The timer runs a round at 02:30 by the server's clock. Change the time in `benang-merah-round.timer` (the `OnCalendar` line), and the user or the paths in `benang-merah-round.service`, then run `daemon-reload` again.

| To | Command |
|---|---|
| See when the next round runs | `systemctl list-timers benang-merah-round.timer` |
| See how the last round ended | `systemctl status benang-merah-round.service` |
| Read its messages | `journalctl -u benang-merah-round.service`, or the log in the work folder |
| Run a round now | `sudo systemctl start benang-merah-round.service` |

Under the service, a round sees the whole system read only, except the work folder, and no home folders at all, and it is stopped after 4 hours in any case (`TimeoutStartSec`), longer than three steps of `TIME_LIMIT` can take. If the wiki's maintenance scripts write somewhere else, for example to the database folder of a wiki on SQLite, to `$wgCacheDirectory` or to its log files, or if the wiki or the code is under `/home`, change the service as its comments say.

### Or with cron

Write this one line in a new file, `/etc/cron.d/benang-merah`:

```
30 2 * * * www-data sh /opt/benang-merah/mediawiki/round/round.sh --quiet
```

With `--quiet`, a round prints nothing when all goes well, so cron only sends mail when something went wrong (if the server can send mail). The log is complete either way.

What a round prints can name the pages of proposals, and it ends up in cron's mail and in the systemd journal, so both are for the wiki's administrators only: send cron's mail to an administrator (a `MAILTO=` line in the cron file), and let only administrators read the journal (on Debian and Ubuntu, the groups `adm` and `systemd-journal`).

### By hand

A round can run at any time with the same command as the first one. When another round is running, from the timer for example, the second one stops at once and changes nothing.

### When curators start their review

Rounds can go on while curators work. Each round carries their work over to the engine's new result, proposal by proposal: groups they confirmed, rejected or merged keep their proposals, a proposal they moved stays where they put it, and labels, notes and priorities follow the group that holds most of their old group's proposals. New proposals land where the engine puts them, marked as new for curators, and a proposal that the engine now puts with a group curators kept is only suggested for it. When a round cannot tell which group a decision belongs to, it keeps the decision on a list for curators instead of guessing. Curators give each decision on that list to a group, or take it off the list, and move each suggested proposal in or turn it down, so that the next round does not suggest it again. The rules, with an example, are in [When the engine runs again](../mediawiki/README.md#when-the-engine-runs-again). Each round's edit summary says what it carried over and what needs a look, so the page history shows it. The [curator guide](curator-guide.md) says all this to curators in plain words, and the **Help** link on `Special:BenangMerah` opens it.

To start again from the engine's groups, for example when the team decides that the groups no longer fit after many new proposals came in, run once with `--force`. The curators' decisions stay in the result page's history, but what it shows starts again from the engine's groups. To stop the rounds, for example when the review is over:

```sh
sudo systemctl disable --now benang-merah-round.timer
```

or put a `#` in front of the cron line.

### Another Wikithon

Change `WIKITHON` in the settings, or for one run only add `--wikithon Wikithon:Another_Name` to the command.

## What each message means

The messages of `round.sh` itself are in English. The messages of its steps are shown as they are, indented by four spaces, and part of the export's report comes in the wiki's language.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | All went well. |
| 1 | A step failed or ran longer than `TIME_LIMIT`, or the round was stopped part way. The wiki shows what it showed before. |
| 2 | A setting, a file or a program is missing or wrong. Nothing ran yet. |
| 3 | Another round is running. Nothing ran. |

### Messages from round.sh

| Message | What it means, and what to do |
|---|---|
| `Round for … started (process …).` | The round started. The number is this round's process number. |
| `Step 1 of 3: exporting the proposals of …` | The export started. The message also says where the question comes from: the wiki, or a file written by hand. |
| `Step 2 of 3: grouping them with the engine.` | The engine is grouping. |
| `Step 3 of 3: saving the result on the wiki.` | The result is being saved on the wiki. With `--dry-run`: only checked. |
| `Done. The result is on the wiki, on the page …` | The round succeeded. Open `Special:BenangMerah` to see it. |
| `Done. This was a dry run, so nothing was saved on the wiki.` | The dry run succeeded. Nothing changed on the wiki. |
| `The files of this round, which held proposals' words, are deleted.` | The export and the engine's result, which hold proposals' words, are gone. This always happens at the end of a round. |
| `Stopped at step 1 of 3 (export), which ended with exit code …` | The export failed. The indented lines above it say why (see the next table). Nothing was saved. |
| `Stopped after step 1 of 3 (export): there is no proposal of … to group.` | No proposal may be used yet: nobody has written one, or nobody has said yes. Read the export's report in the log. |
| `Stopped at step 2 of 3 (grouping), which ended with exit code 3. The engine's model files are missing or damaged …` | The engine's model is missing or damaged, and was not downloaded. Run `--fetch-model` once (install step 6). |
| `Stopped at step 2 of 3 (grouping), which ended with exit code …` | The engine failed. The `benang-merah: error:` line above it says why and what to do. |
| `Stopped at step … of 3 (…): it ran longer than the time limit of …` | The step ran longer than `TIME_LIMIT` and was stopped. In step 2 the first download of the model, on a slow connection, can take long: fetch it ahead with `--fetch-model` (install step 6). Otherwise raise `TIME_LIMIT` in the settings. Nothing was saved, unless step 3 had saved the whole result just before. |
| `Stopped at step 3 of 3 (saving), which ended with exit code …` | The result was not saved. The indented lines above it say why (see the next table). |
| `The round was stopped (TERM) before it ended.` | The round was stopped, for example with Ctrl+C or `systemctl stop`. The wiki shows what it showed before, or the new result if step 3 had saved it already. |
| `Another round is still running (process …), so this one did not start.` | Another round is running; wait for it to end. The lock ends with the round, however it ends, so a round cut off when the server went down keeps no round out. |
| `A round that stopped without cleaning up (process …) left its lock behind; it was removed.` | A round of an earlier version of `round.sh` was cut off, for example when the server went down, and its lock folder was cleaned up. Nothing to do. |
| `The lock … cannot be made` | `round.lock` in the work folder is not a file that `www-data` may write. Repeat install step 5. |
| `Settings: …` | Something in the settings file is wrong; the message names the line and the setting. Fix it in `/etc/benang-merah/round.conf`. |
| `There is no maintenance/run.php in …` | `WIKI` is not the MediaWiki folder. Set it to the folder that holds `LocalSettings.php`. |
| `PHP is not found as "php".` | PHP for the command line is not installed, or is somewhere else. Install it, or set `PHP` to its full path. |
| `The engine is not found at …` or `The engine at … does not start.` | The engine is not installed, or needs installing again. Repeat install step 3. |
| `QUESTION is …, but that file cannot be read.` | The file is not there, or `www-data` may not read it. The same goes for `DICTIONARY` and `NEEDS_CARE`. |
| `The work folder … cannot be created or written to by this user.` | Repeat install step 5. |
| `The command flock is not found.` or `The command timeout is not found.` | Install util-linux (for `flock`) or GNU coreutils (for `timeout`). |
| `The model … is not downloaded in …, and OFFLINE is yes.` | From `--check`: run `--fetch-model` once. |
| `The model … could not be downloaded.` | From `--fetch-model`: check the internet connection and try again, or copy the model from another machine (install step 6). |

### Messages from the steps

| Message | What it means, and what to do |
|---|---|
| `Exported responses: …` | The number of proposals exported. |
| `Left out: …` (`Tidak diekspor: …`) | The number of proposals left out, by reason: no consent, opted out, not reviewed yet, and so on. That is the consent rule at work ([Privacy](../mediawiki/README.md#privacy)). |
| `Records with each field: …` | How many proposals have each field. A 0 usually means a property name in `$wgBenangMerahFieldMap` is not the one the wiki uses. |
| `Question: in id, en, written to …` | The Wikithon's question was found on its page, in these languages. |
| `Warning: … holds no question in the properties …` | The Wikithon's page does not store its question. The round still runs, but the result has no question. See [The Wikithon's question](#the-wikithons-question). |
| `The "SemanticMediaWiki" extension must be installed for this script to run.` | The export needs Semantic MediaWiki, which only runs on MediaWiki 1.43 ([tested versions](../mediawiki/README.md#tested-versions)). |
| `The export stopped before reading any proposal, because a setting is not usable:` | A Benang Merah setting in `LocalSettings.php` cannot be used, such as a consent category whose page does not exist yet. The next line says which. |
| `No page has … as its "…", so nothing was exported and no file was written.` (`Tidak ada halaman yang mencantumkan … sebagai "…"-nya, …`) | No page names this Wikithon: the name in `WIKITHON` is not the title of the Wikithon's page, most often because of a typo. Fix it in `/etc/benang-merah/round.conf`. |
| `… does not hold a grouping result that this wiki can read:` (`… tidak berisi hasil pengelompokan yang dapat dibaca wiki ini:`) | The result page was changed outside Benang Merah, such as by an XML import, into something the wiki cannot read; the lines below say what. Undo that change in the page's history, or run the round with `--force` to save the new result over it. |
| `The database is currently locked to new entries and other modifications …` (`Pangkalan data sedang dikunci …`) | The wiki is in read-only mode, for example during maintenance, so nothing was saved. The message ends with the reason the administrator gave. Run the round again once the wiki is writable. |
| `"…" is not a valid value of the property "Response wikithon".` | The name in `WIKITHON` does not fit the Wikithon property. Write the title of the Wikithon's page exactly. |
| `benang-merah: … proposals: … in … groups …` | The engine's summary: how many proposals, groups, unique voices, and proposals flagged for a person to read. |
| `benang-merah: error: … the proposals are for …, but the question is …` | The `id` in the question file written by hand is not the Wikithon that was exported. Make them the same. |
| `Created …` or `Updated …, revision …` | The result is saved on the wiki, with its revision number. |
| `… already holds this result; nothing to do.` | The wiki already holds exactly this result. |
| `As the curators had worked on it, the import carried over the curators' work: …` | The new result is saved with the curators' work carried over to it, and the rest of the line says what needs a look ([When curators start their review](#when-curators-start-their-review)). The edit summary in the page history says the same. |
| `… already holds this result, with the curators' work carried over; nothing to do.` | The result was imported before, and the curators' work is already carried over to it. |
| `The result page changed while this was being saved, so nothing was saved. …` (`Halaman hasil ini berubah ketika sedang disimpan, …`) or `Edit conflict.` (`Konflik penyuntingan.`) | A curator saved a change after the import had read the page. The import saved nothing, so that change is still there. Run the round again, and it carries that change over too. |
| `The page keeps no copy of the words of the … quoted proposals …` | As expected: the result page points to the proposals and quotes none of them. |
| `Carrying the curators' work over gave a result that is not valid, so nothing was saved. …` | The curators' work could not be carried over to the new result; the lines above it say what does not fit. Run the round with `--force` to save the new result as the engine made it: the curators' decisions stay in the page's history ([When curators start their review](#when-curators-start-their-review)). |
| `This result would take up …, more than the … that a page on this wiki may hold, so it was not saved.` | The result is too large for one wiki page. A wiki administrator can raise `$wgMaxArticleSize` ([how many proposals](compatibility.md#10-how-many-proposals)). |
| `There is no user called "…".` | The name in `SAVE_AS` is not a wiki user. Fix it, or remove the setting. |

## Updating

Update by moving to a newer release once you have read its notes, and go back to the one before if the new one does not work. Update outside the hours of a round, or stop the schedule first. Back up the wiki's database before you start, as before any run of `update.php` ([MediaWiki's guide](https://www.mediawiki.org/wiki/Manual:Backing_up_a_wiki)): what an update changes in the database, only that backup can take back.

1. **Note the release you run, and read what came after it.**

   ```sh
   PREVIOUS=$(git -C /opt/benang-merah describe --tags)
   echo "$PREVIOUS"
   ```

   It prints the release you run now, such as `v0.2.0`. Write it down: going back returns to it. Then read the notes of every release after it, on the [releases](https://github.com/raulilma/benang-merah/releases) page or in [CHANGELOG.md](../CHANGELOG.md). Their sections on upgrading list what each release needs beyond the steps here; follow them in order.

2. **Get the newer release, and check it.**

   ```sh
   VERSION=$(curl -fsSLI -o /dev/null -w '%{url_effective}' https://github.com/raulilma/benang-merah/releases/latest)
   VERSION=${VERSION##*/v}
   echo "$VERSION"
   git -C /opt/benang-merah fetch --tags origin
   git -C /opt/benang-merah checkout "v$VERSION"
   COMMIT=$(git -C /opt/benang-merah rev-parse HEAD)
   echo "$COMMIT"
   ```

   This takes the newest release. To move to one in between first, leave out the first two lines and set `VERSION` to its number instead. Then check it with the three commands that check the copy in [install step 1](#1-get-a-release-and-check-it), and go on only when the check passes.

3. **Bring the rest in line with it.**

   ```sh
   cd /opt/benang-merah/engine
   UV_PYTHON_INSTALL_DIR=/opt/benang-merah/python uv sync --locked --no-dev
   sudo -u www-data sh /opt/benang-merah/mediawiki/round/round.sh --check
   sudo -u www-data sh /opt/benang-merah/mediawiki/round/round.sh --dry-run
   ```

   - Moving to a release changes the extension, the engine and `round.sh` at once, since the wiki uses the extension through a link to this folder.
   - `uv sync --locked --no-dev` brings the engine's Python packages in line with the new version, and removes the engine's development tools if an earlier install put them in.
   - Run `update.php` after every update, as for any extension: `cd /var/www/mediawiki && sudo -u www-data php maintenance/run.php update --quick`. The update that first records each revision's consent answer as it is saved makes a table for it; right after that update, run `sudo -u www-data php maintenance/run.php BenangMerah:recordConsentAnswers` once, before anyone changes the response template. Run it again right after the update that first records each revision's age band, which adds a column to that table: it fills in the age band of the revisions recorded before. Running it again records only what is still missing, and never reads now a revision saved since answers are recorded, unless it is named with `--pages` or `--revisions`.
   - When `--check` says the model is not downloaded, the new version uses another model: run `--fetch-model` once more.
   - When `benang-merah-round.service` or `.timer` in the folder `mediawiki/round` changed, copy them to `/etc/systemd/system/` again and run `sudo systemctl daemon-reload`.

### Going back

When the new release does not work on the wiki, go back to the release you wrote down in step 1. In a new shell, set `PREVIOUS` to it first.

```sh
git -C /opt/benang-merah checkout "$PREVIOUS"
cd /opt/benang-merah/engine
UV_PYTHON_INSTALL_DIR=/opt/benang-merah/python uv sync --locked --no-dev
sudo -u www-data sh /opt/benang-merah/mediawiki/round/round.sh --check
```

As after an update, copy the systemd files again if they changed. Going back changes the code, not the wiki: what `update.php` added to the database stays. A result that the newer release saved in a format the older one does not read is not shown on `Special:BenangMerah`, which says why, and the next round stops at step 3 with `… does not hold a grouping result that this wiki can read:` (`… tidak berisi hasil pengelompokan yang dapat dibaca wiki ini:` on an Indonesian wiki), which the [messages from the steps](#messages-from-the-steps) explain. To take everything back, restore the backup made before the update. Go back only to a release the wiki ran before, and never to 0.1.0: its files carry no attestation, and it uses every proposal whose writer did not opt out.

### On a test wiki

A test wiki, which holds no real proposals, can follow main instead, to try what is coming before it is released. In install step 1, leave out `--branch "v$VERSION"` and the check, since main is no release. To update, run `git -C /opt/benang-merah pull` in place of steps 1 and 2 above. A copy of a release cannot pull, since it is on no branch.

## Removing everything

Benang Merah keeps more on a wiki than its pages: three tables, a log that only those with the right `benangmerah-consent` can read, change tags, watchlist entries and a group of users. These steps remove all of it, in this order: `removeData.php` needs the extension installed, and its tables can go only once it is out of `LocalSettings.php`. The [extension's README](../mediawiki/README.md#removing-it) lists everything it keeps and where.

1. **Stop the schedule.**

   ```sh
   sudo systemctl disable --now benang-merah-round.timer
   sudo rm /etc/systemd/system/benang-merah-round.service /etc/systemd/system/benang-merah-round.timer
   sudo systemctl daemon-reload
   ```

   With cron: `sudo rm /etc/cron.d/benang-merah`.

2. **Decide two things with the host and the curators.** Neither can be undone.

   - **The result pages.** Step 4 deletes every page `BenangMerah:<Wikithon name>` and its talk page, and removes every revision of them for good, also those deleted before: from the database, not only from view. A result's latest revision keeps pointers to proposals, each group's keywords and the curators' decisions, labels and notes; revisions saved by earlier versions also hold the words of the proposals they quoted and the screening reasons ([results saved by earlier versions](../mediawiki/README.md#results-saved-by-earlier-versions)). To keep what the curators decided, save the latest revision of each result page first, in the wiki's folder: `sudo -u www-data php maintenance/run.php dumpBackup --current --filter=namespace:2440 > results.xml`, with the wiki's own number if it picked another, and keep that file as carefully as a backup. A wiki cannot show a result without the extension, so a host who wants the results on the wiki keeps the extension and hides the older revisions instead.
   - **The consent log.** The curators' records of consent, of withdrawals and of guardians' agreements, each with the curator's reason. The extension lets only users with the right `benangmerah-consent` read it. Once it is gone, MediaWiki shows that log to everyone who can read the wiki, and a guardian's record says that a writer is under 18. Delete it in step 4 with `--consent-log`, or keep it with `--keep-consent-log` and add this line to `LocalSettings.php` before step 5, so that only administrators can read it:

     ```php
     $wgLogRestrictions['benangmerah'] = 'deletelogentry';
     ```

3. **See what there is, and take the results off other pages.**

   ```sh
   cd /var/www/mediawiki
   sudo -u www-data php maintenance/run.php BenangMerah:removeData
   ```

   This changes nothing. It counts the result and talk pages and their revisions, the deleted ones, the watchlist entries, the consent log entries, the change tags and the tables, and lists the pages that show a result with `{{#benangmerah:}}`, such as a Wikithon's issue page. Without the extension those pages show that code as plain text, so edit them as the community wishes.

4. **Remove what the extension keeps**, while it is still installed:

   ```sh
   sudo -u www-data php maintenance/run.php BenangMerah:removeData --remove --consent-log
   ```

   Or `--keep-consent-log`, as decided in step 2. With neither, it refuses to start while the log has entries. It deletes every result page and talk page as MediaWiki deletes a page, so their links, search entries and the rows the extension keeps for them go too, and the deletion log gets an entry for each, with the reason "Benang Merah is being removed from this wiki", in the wiki's language (`--reason` gives another). Then it removes every revision of them for good, with their text and the edit summaries that nothing else uses, takes them off every watchlist, deletes the change tags `benangmerah-import` and `benangmerah-curation`, and, with `--consent-log`, the consent log with the curators' reasons. It never changes a proposal page. Last, it shows what is left, which should be the tables alone. When a page could not be deleted, it says which and why; run it again once that is fixed. Where the wiki keeps the text of its revisions in external storage, it says how many texts are there, for the database's administrator to remove. MediaWiki's own `deleteArchivedRevisions.php` would not do: it empties the archive of the whole wiki and leaves the text in the database.

5. **Take the extension out.** Take `wfLoadExtension( 'BenangMerah' );`, the `$wgBenangMerah...` settings and any line that gives the right `benangmerah-curate` or `benangmerah-consent` out of `LocalSettings.php`. Then:

   ```sh
   sudo -u www-data php maintenance/run.php sql /opt/benang-merah/mediawiki/BenangMerah/sql/drop-tables.sql
   sudo -u www-data php maintenance/run.php emptyUserGroup benangmerah-curator
   sudo rm /var/www/mediawiki/extensions/BenangMerah
   ```

   The first command drops the three tables, with the wiki's table prefix if it has one, on MySQL, MariaDB, SQLite or PostgreSQL: `benangmerah_answer`, what each revision of a proposal page answered when it was saved, such as whether it said yes or no, and whether its age band was 18 or over; `benangmerah_screening`, the reasons of the engine's flags and its notes, for those with the right `benangmerah-consent`; and `benangmerah_reading`, which results name which proposal, and on which page. It drops each whole, whatever rows it still holds. It also deletes the note `update.php` keeps of when the extension began to record answers, so that installing it again starts afresh. The second takes everyone out of the curators' group; run it again for any group the wiki made for either right.

6. **Delete the settings, the work folder and the code.** The work folder holds the log and the model.

   ```sh
   sudo rm -r /etc/benang-merah /var/lib/benang-merah /opt/benang-merah
   ```

7. **Clear uv's cache**, as the account that installed it: `uv cache clean`. To remove uv itself, follow [its guide](https://docs.astral.sh/uv/getting-started/installation/#uninstallation).

What stays on the wiki: the proposal pages, exactly as their writers wrote them, and the consent and opt-out categories; MediaWiki's own logs of the result pages, which name the Wikithon and say who created, imported, moved, protected or deleted each, as for any page; the consent log, if the host kept it; edit summaries and reasons that something else on the wiki also uses, since MediaWiki keeps each text once for everything that says it; and MediaWiki's note of who was once a curator. MediaWiki's caches drop what they hold of the results as it expires, and the extension's own entries there expire within a week, except a note of when each result last changed, which holds only a time and a page number and is kept for a year. When the object cache refused to purge those entries, the purge waits in the job queue until it runs, as a job that holds only page numbers; one still waiting once the extension is out stays until `sudo -u www-data php maintenance/run.php manageJobs --type=benangMerahPurgeDecisions --action=delete` deletes it. Backups made before still hold all of it: delete them as the host's rules for backups say.

## Licence

This document is licensed under [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt).
