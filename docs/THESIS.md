# The thesis: total recall as an engineering discipline

Why yore records what it records, and why it should record more, not less.

## The claim

The machine is part of the self. Not a tool the self uses, an extension of the loop
between intent and work. If that is true, then the data the machine produces is not
exhaust, it is memory. Every focus change, every commit, every battery dip, every
sentence spoken into the mic is a point in the life of a human-machine system, and a
system that cannot recall its own life is partly blind.

So the rule is: **track it, store it, never rewrite it.** Every observable data point,
captured as it happens, in an append-only record. This is the quantified-self movement
taken past the fitness tracker and applied to the whole system a person actually lives
in. Total recall, built as software, on the machine itself.

## Ancestry

This is not a new idea here, it is a restored one. The earlier record has it twice:

- The life-log proposal: "monitor every second of being," continuous capture with a
  deconstruction step so storage stays bounded. The philosophy was written down before
  there was a working observer.
- The central gateway: one system with a giant memory of everything, asked "what is
  going on" and answering from the record.

yore is that idea made real. The thesis exists so the lineage is not lost: the observer
that began as a small event logger was always the first piece of the life-log.

## The reversal, stated honestly

There was a point where logging was turned off and the stored history cleared. That was
correct at the time, and the reason matters: it was accidental logging. A prototype
wrote events with no schema discipline, no cadence, no retention, and no consumer. Noise
with a storage cost and no purpose is just debt.

Deliberate capture is the opposite of that. It has a schema, a cadence per signal, a
retention model, and a consumer: the briefs, the TUI, the self-model in yana that reads
the rollups. The distinction is not on versus off. It is whether the record has a reason
to exist and something that reads it.

The kill-switch stays (`yore logging off`), and that is the point. Capture is a choice
the system can refuse, not a trap that cannot be escaped. A life-log you cannot turn off
is surveillance. A life-log you chose and keep is memory.

## The principles

1. **Local only.** Nothing leaves the machine. No telemetry, no sync, no cloud.
2. **Append-only.** Events are written once and never rewritten. History can be
   summarised but not relabeled; a correction is a new event, not an edit of the old.
3. **Change-triggered first, sampled second.** Record the moment something changes where
   a signal exists; fall back to periodic sampling only where it does not.
4. **Every data point is kept.** Rollups add a queryable layer on top; they never
   replace the raw events. "Store every data point" means the raw record survives.
5. **Metadata over content by default.** A clipboard event records that a clipboard
   action happened and how large it was, not the text. Capture content only where you
   explicitly opt in. The record of a life is about the shape of the life, not a copy of
   every secret in it.
6. **A forbidden path is never read.** Some paths stay outside the record by rule.
7. **The record has a consumer.** Capture with nothing that reads it is debt. If no
   brief, view, or model uses a signal, it does not get recorded until one does.

## What it becomes

With the full record, the system can answer questions about itself that a person cannot
answer from memory. What was I working on before the meeting. How much did the laptop
actually sleep last week. Which repo went quiet. What changed in the hour before the
battery fell off a cliff. Not by asking a model to guess, but by reading the record it
already kept.

That is the thesis. The machine remembers, so the person does not have to, and the
memory is theirs alone.
