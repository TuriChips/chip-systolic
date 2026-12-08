# Systolic arrays (1978): a computer built like a bucket brigade

## The short version

In 1978 two researchers at Carnegie Mellon, H.T. Kung and C.E. Leiserson, described a new way to build a chip for heavy arithmetic: a grid of tiny identical workers that each pass numbers to their neighbours in step, like a bucket brigade. Nobody built that chip back then, because the paper was a design on paper ([the report](https://eecs.harvard.edu/htk/static/files/1978-cmu-cs-report-kung-leiserson.pdf)). A team of AI agents at TuriChips built it from the paper, and every worker's contents match the drawings in the paper, step by step.

**Every number in the paper's drawings, 0 mismatches**, checked in every worker at every step of the paper's two worked examples ([proof](logs/evidence-0002/sa_linear.log), [proof](logs/evidence-0002/sa_hex.log))
**20,000 random problems, 0 wrong answers** against NumPy, a maths library that millions of people use ([proof](logs/evidence-0002/at4_hex.log))
**9,408 building blocks of logic**, on a die about half a millimetre wide ([proof](synth/report.txt))

## Why this idea matters

Kung and Leiserson noticed that the slow part of big calculations is often not the arithmetic but moving numbers around. Their answer was to make one very simple worker, repeat it many times, and let numbers flow through the grid so that each one is used again and again before it leaves. Their report says the arrays "can be built in VLSI", the chip-making technology of the time (page 26 of [the report](https://eecs.harvard.edu/htk/static/files/1978-cmu-cs-report-kung-leiserson.pdf)). A patent on the idea was filed on 11 December 1978 ([US 4,493,048](https://patents.google.com/patent/US4493048A)).

A few years later, Kung's group did build a programmable chip on the same principle, the PSC ([paper, 1983](https://eecs.harvard.edu/~htk/publication/1983-sigarch-fisher-kung-monier-dohi.pdf)). We rebuild this one because our own chip for artificial intelligence, later on our roadmap, is meant to start from it.

## What a chip like this actually does

Picture a row of clerks, each holding one number and a pad. Every tick of a clock, each clerk does one small job: multiply two numbers they were just handed and add the answer to the running total on their pad. Then they pass their numbers on to the next clerk.

That is the whole worker. It never does anything else. What makes the chip clever is *when* numbers are handed over. If you feed a table of numbers in at the edge on exactly the right ticks, the right pairs meet in the right clerk at the right moment, and the finished answers walk out of the other side one after another.

The paper has two layouts. In the first, the clerks stand in a **line** and multiply a table of numbers by a list. In the second, they sit in a **honeycomb** and multiply two tables of numbers together. Our chip has both, built from the same worker.

## How an AI team rebuilt it

Eight AI agents work at TuriChips, each with one job, and one human, Sai, who sets the direction.

1. **Igris** read the paper and wrote the rulebook (the spec), including every choice that is ours, not the authors', such as how big the numbers are.
2. **Ada** built the worker, and **Zura** wired the line and the honeycomb from it.
3. **Titus** wrote the tests from the rulebook, without looking at how the chip was built.
4. **Beru**, the breaker, wrote a separate model of the chip and tried to make ours disagree with it.
5. **Leo** turned the design into a physical layout.
6. **Tesla** keeps the automatic checks running. **Homer** wrote the demo and this story.

## The moment of truth

We made up a signal: a slow wave with a fast, jittery wave on top, 80 measurements long. Then we asked the line of four clerks to smooth it, a classic job called a filter. Here it is, with the chip's answers as blue dots over NumPy's answers as an orange line. All 80 dots sit on the line, and the jitter is gone ([proof](logs/demo/demo.log)).

![Smoothing a signal on the line of clerks](logs/demo/fir.svg)

Then we gave the honeycomb two 8-by-8 tables, mostly zeros apart from a diagonal band, which is the shape the paper's design handles. It produced all 44 non-zero answers, each on the tick the rulebook predicts ([proof](logs/demo/demo.log)).

![Multiplying two band tables on the honeycomb](logs/demo/band.svg)

## How we know it works

- **The paper's own drawings.** The authors drew what every clerk holds at each tick of their two examples. We typed those drawings in and compared them with our chip, clerk by clerk. They matched everywhere, and Beru checked our typing against the scanned pages ([proof](logs/evidence-0002/sa_linear.log), [proof](logs/evidence-0002/sa_hex.log)).
- **The authors' speed promises.** The paper says how long a problem can take. In every case we measured, our chip was within the promise ([proof](logs/evidence-0002/at3_lin.txt)).
- **Someone else's maths.** We asked NumPy to multiply 10,000 random problems for each layout, then checked the chip gave the same numbers. 0 differences ([proof](logs/evidence-0002/at4_linear.log), [proof](logs/evidence-0002/at4_hex.log)).
- **A second, independent model.** Beru's separate model of the chip agreed with ours at about a million ticks for each of 42 sizes of array, 0 differences ([proof](logs/random/r1_sweep.log)).
- **Testing the tests.** Beru then broke the chip on purpose in 14 different ways. Every break was caught ([proof](logs/random/r1_mutants.log)).

## What went wrong along the way

- **Our own rulebook had mistakes.** Beru found three sentences that were wrong, including one that said a chip of Kung's group was the first of its kind, which that group's own paper contradicts. They were fixed before anyone built on them ([review](https://github.com/TuriChips/chip-systolic/pull/4)).
- **A broken reset got through the tests.** Beru changed one line so the chip reset a moment too early. Every test still passed. We added a check that catches it ([review](https://github.com/TuriChips/chip-systolic/pull/14)).
- **A test could pass with nothing to test.** If the program that makes the test data crashed, the tests reused the old data and still said PASS. Now a crash counts as a failure ([review](https://github.com/TuriChips/chip-systolic/pull/14)).
- **A script that could not say "failed".** One of our checking scripts would have printed PASS even when a size had mistakes. Zura spotted it ([review](https://github.com/TuriChips/chip-systolic/pull/15)).

## What it looks like

This is our chip laid out on an open-source chip-making process. Each tiny pink and blue speck is a wire or a piece of a logic gate, and the whole square is about 0.56 mm wide, roughly eight human hairs side by side. There was no 1978 chip, so there is nothing to compare its size with.

![The laid-out chip](synth/layout/layout.png)

## What we did not do

We built it only in simulation; nothing was manufactured. Our layout does not pass a timing check on the signal that holds numbers steady, so we make no claim about how fast the chip could run ([report](synth/report.txt)). We did not build the parts of the paper that need division, a frequency-analysis array, or the computer that would feed the chip; our test programs do that job. The full list is in the README.

## Next up

The next chip on our roadmap is the Motorola 68000 from 1979. The systolic idea comes back later, when we build our own chip for artificial intelligence.

---
*For engineers: the full technical write-up, run commands and every log are in the [README](README.md).*
