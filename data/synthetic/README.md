# Synthetic Wikithon

**Everything in this folder is invented.** No policy proposal here was written by a real young person, and none is copied, adapted or paraphrased from a real wiki. Names of schools and people do not appear.

The folder exists so that tests, the demo site and the development wiki never need anyone's real writing.

## The question

> **id:** Apa yang bisa dilakukan sekolah supaya siswa berani bercerita saat sedang tidak baik-baik saja?
>
> **jv:** Apa sing isa ditindakake sekolah ben siswa wani crita nalika atine lagi ora kepenak?
>
> **en:** What can schools do so that students feel able to speak up when they are not okay?

Mental health at school was chosen because it comes up in youth consultations everywhere and because it needs care: the proposals show why a tool like this must keep every voice and never profile anyone.

## Files

| File | What |
|---|---|
| `wikithon.json` | The question, as the `wikithon` object of the clusters schema, with `"source": "synthetic"`. |
| `responses.jsonl` | 72 proposals in the [input format](../../docs/data-format.md), one response per line. |
| `dictionary.tsv` | 165 Javanese words with Indonesian glosses, used to demonstrate dictionary reading aids. Lines starting with `#` are comments. |
| `responses.unrelated.jsonl` | 40 invented Indonesian sentences, each on a topic of its own (a rendang recipe, the national football team, chilli prices, Mount Bromo at sunrise), none of them an answer to the question. The evaluation uses them to check that the engine does not invent groups where proposals share nothing ([#136](https://github.com/raulilma/benang-merah/issues/136)). |

## What the proposals look like

The proposals imitate the register of school students aged 16 to 21 writing on a wiki form: casual Indonesian with English loanwords, Javanese *ngoko* (including one proposal in the Surabaya dialect), English, and proposals that carry the author's own Indonesian version next to a Javanese or English one.

| Original language | Proposals |
|---|---|
| Indonesian (`id`) | 39 |
| Javanese (`jv`) | 20 |
| English (`en`) | 11 |
| No text | 2 |

The original language follows the rule in the [data format guide](../../docs/data-format.md#original-language).

Most proposals share one of eight ideas, written in different words and languages: a counselling room that feels safe, trained peer listeners, anonymous ways to speak up, teachers who notice and do not shame, less academic pressure, bullying handled seriously, learning about mental health, and bringing parents in. Six proposals each hold an idea nobody else raised (a quiet room, art, a school garden, a student podcast, humane school hours, sport).

Nine entries are there to be flagged:

| Entries | Expected flag |
|---|---|
| `Sintetis_064`, `Sintetis_065` | `empty` (no text, or only spaces) |
| `Sintetis_066`, `Sintetis_072` | `placeholder` (form default title or text) and `too_short` where it applies |
| `Sintetis_067` | `too_short` |
| `Sintetis_068` | `duplicate` of `Sintetis_018` (resubmitted with one word changed) |
| `Sintetis_069` | `duplicate` of `Sintetis_035` |
| `Sintetis_070` | `field_mismatch` (English typed into the Indonesian field) |
| `Sintetis_071` | `field_mismatch` (Indonesian typed into the Javanese field) |

## The `meta` field

Each record carries `meta.synthetic: true`, an invented `meta.age_band`, and `meta.intended_idea`, the idea the proposal was written to express. The engine never copies `meta` into its output. `intended_idea` is there only for sanity checks on this dataset; it is the writer's intention, not ground truth about how real young people express themselves, and scores against it are not evidence that the tool works on real Wikithons.

## The word list

`dictionary.tsv` is a small hand-made list that covers the Javanese words in this dataset. It is not a community dictionary and should not be used as one. On a real wiki, Benang Merah would read the wiki's own dictionary, maintained by its community, where one exists.

## Licence

This folder is licensed under [CC BY-SA 4.0](../../LICENSES/CC-BY-SA-4.0.txt).
