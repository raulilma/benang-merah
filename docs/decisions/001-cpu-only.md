# 001: The engine runs on an ordinary CPU

[Bahasa Indonesia](001-cpu-only.id.md)

- **Status:** decided, open for review with the panel
- **Decided by:** the maintainer
- **Date:** 2026-12
- **Panel review:** not yet

Since [#157](https://github.com/raulilma/benang-merah/pull/157), a wiki that needs the same groups on every CPU can use `e5-small-fp32`, the same model in its full precision file, for about twice the time, about 365 MB more memory and 3.6 times the download ([the same groups on any CPU](../../engine/README.md#the-same-groups-on-any-cpu)). The default stays `e5-small`.

## Context

Benang Merah is meant to run on the community's own server ([principle 4](../principles.md#4-it-stays-at-home)), and a community should be able to keep running it without a GPU, a cloud account or a vendor ([principle 9](../principles.md#9-small-and-affordable)). Bigger models, or a paid service, might group some languages better, but they would put the tool out of reach of a small wiki, or send proposals off its server.

## Decision

The engine runs on an ordinary CPU, through ONNX Runtime's CPU provider, with small multilingual models; the default is `e5-small`. Each model is downloaded once from a public source, pinned to a commit and checked against its SHA-256, then run offline. There is no GPU path and no hosted model.

## Consequences

- A small server is enough, and what it costs in time and memory is measured, not guessed ([speed and memory](../../engine/README.md#speed-and-memory)).
- Nothing leaves the server, and no outside service can change under the community's feet.
- Only small models fit. In the [evaluation](../evaluation.md#default-model), bigger models find translations a little better but need several times the memory and time, and Buginese and Madurese lag behind the other focus languages.
- Calculations on a CPU round a little differently from one machine to another. Since [#24](https://github.com/raulilma/benang-merah/issues/24) the engine picks its threshold from fixed steps, so small differences move it less often, but a proposal near the edge of a group can still join another group on another machine. Each result records the CPU it was made on and marks the groups that sit at the edge ([how often this happens](../../engine/README.md#results-on-other-cpus)).

## Open questions for the panel

- If small models serve a language badly, what would help its writers most: a bigger model on a bigger server, word lists from speakers, or people reading those proposals with extra care?
- Is it fair that a proposal near the edge of a group can land in another group on another machine, as long as curators can see which groups sit near the edge?
