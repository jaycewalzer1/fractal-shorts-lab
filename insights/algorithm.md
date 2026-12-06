> Background note. Where it names `PLAYBOOK.md`, `model/`, `plan/` or `specs/`, those were folded into `OPTIMAL.md` and `insights/INSIGHTS.md` or removed on 2026-12-06.

# The Shorts algorithm: what is known, how we score, and is modeling it worth it

Last researched 2026-11-27. Claims are tagged by how much weight they can carry:
**[YT]** said by YouTube or its staff, **[3P]** third-party analysis or creator observation, **[OURS]** our own channel data.

## What is actually known

1. **It is a per-viewer feed, not a leaderboard.** Each Short is shown to a small group of likely viewers, the system reads whether they watched or swiped, and reach widens or narrows from there. YouTube does not publish weights, batch sizes or thresholds. [YT via Todd Sherman 2023 and Todd Beaupre 2026, summarized by [Fliki](https://fliki.ai/blog/youtube-shorts-algorithm) and [Search Engine Journal](https://searchenginejournal.com/youtube-explains-how-shorts-algorithm-works/494953)]
2. **The first gate is viewed vs swiped away.** Studio reports it as "Stayed to watch" next to "Shown in feed". YouTube staff have called it a great metric without confirming it is the literal ranking input. [YT, via [Metricool](https://metricool.com/youtube-shorts-algorithm), [OutlierKit](https://outlierkit.com/resources/youtube-shorts-algorithm/)]
3. **After the gate: watch time, percent viewed, and satisfaction** (likes, shares, comments, surveys, "not interested"). [YT, via [Buffer](https://buffer.com/youtube-algorithm/)]
4. **Public views are a reach number now.** Since March 31, 2025 a Short's view counts on every start and every loop with no minimum watch time. The old definition lives on as "engaged views", which excludes loops and is what monetization uses. [YT, via [TechCrunch](https://techcrunch.com/2025/03/26/youtube-is-changing-how-youtube-shorts-views-are-counted), [Mubert](https://mubert.com/blog/?p=5501)]
5. **Shorts and long-form are ranked by separate systems**, and the Shorts feed deliberately mixes in more variety because people flip through hundreds of videos. [YT, via [Yahoo/TechCrunch](https://finance.yahoo.com/news/youtube-demystifies-shorts-algorithm-views-161321949.html)]
6. **Explore then exploit.** A new Short gets a seed audience; weak response caps it, strong response expands it; expansion eventually hits a ceiling. [3P, [vidIQ](https://vidiq.com/blog/post/youtube-shorts-algorithm/)]
7. **Looping and completion are widely believed to be rewarded.** Plausible and consistent with our data, but the specific numbers that circulate (for example ">85% completion gets a boost") have no traceable source. [3P, [dev.to](https://dev.to/kyle_clipspeedai/reverse-engineering-the-youtube-shorts-algorithm-in-2026-signals-ml-and-what-actually-moves-the-ep6)]
8. **Hashtags, post time and posting frequency have no confirmed ranking effect.** YouTube's line is that there is no magic number of posts and that titles and descriptions give the system only limited information. [YT, via [TechCrunch](https://techcrunch.com/2022/06/24/mrbeast-explain-algorithm-youtube-vidcon/), [Buffer](https://buffer.com/resources/youtube-shorts-algorithm/)]

## The risk that applies to this exact project

YouTube's "Generic or Repetitive Content" policy (the renamed "inauthentic content" rule, clarified July 2026) targets videos that look template-made or that would feel repetitive to someone watching several in a row from one channel. Coverage of it lists near-identical videos with minimal differences and large volumes built on one template as examples. [YT policy, via [Tubefilter](https://www.tubefilter.com/2026/07/13/youtube-inauthentic-content-monetization-policy-update/), [TechCrunch](https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/), [Search Engine Land](https://searchengineland.com/youtube-ai-shorts-duplicate-content-460353)]

- It is a **monetization** rule first. The channel is not in the Partner Program yet, so the near-term cost is zero, but it decides whether this channel can ever be monetized.
- YouTube has also **terminated** channels under it (16 channels in January 2026, per [The Next Web](https://thenextweb.com/news/youtube-ai-slop-crackdown-faceless-creators-collateral-damage)).
- A separate confirmed ranking change (October 2026) cuts reach for re-uploads and favors original clips. [OutlierKit, above]

Three slight variations a day of one zoom is the pattern this policy describes. What we do about it: every video gets a different zoom target or set, never just a recolor of a previous render; the trial slot keeps real format variety on the channel; and explainer-style content gets mixed in over time. Rule 5 in `PLAYBOOK.md` enforces this.

## How our videos score against the known signals [OURS, snapshot 2026-11-27]

| signal | our zooms | read |
|---|---|---|
| Stayed to watch | 41-53% on small-reach videos, 27.5% on the hit | Normal pattern: the number falls as reach widens. Third-party guides tend to call 60-70%+ strong, so the first second is our weakest signal. |
| Percent viewed | 125-147% on 9-10s videos, 76-117% on 14-27s | Strongest signal we have. The loop is doing the work. |
| Shares | 3 on 50k views for the hit, 0-1 elsewhere | Very low. |
| Comments | 0-2 per video | Very low. |
| Subs per 1k views | about 0.5 on the hit | Low. |
| Traffic source | about 96% Shorts feed | Titles, descriptions and hashtags are barely seen. |

So the channel is winning on one signal (rewatch) and losing on the rest. The cheapest lever by this table is the first second, then anything that earns a share.

## Is reverse engineering it worth it?

**Mostly no. A small part of it is.**

Evidence for building a model of the algorithm:
- The public signal list is short and stable, and Studio exposes most of it per video, so each video can be scored on the same axes the system uses.
- Our data already lines up with it: percent viewed is the best predictor of views so far (rank correlation +0.69, n=8).

Evidence against:
- No weights, thresholds or batch sizes are public, and every specific number in circulation is third-party guesswork.
- Distribution is per-viewer and has a random seed audience. The same video can land 2k or 50k. With 3 videos a day we get about 20 data points a week, far too few to fit anything with more than two or three parameters.
- The system changes without notice (the view definition changed in 2025, originality weighting in 2026).
- Anything we "learn" about the algorithm is indistinguishable, in our data, from learning what viewers like. YouTube's own advice is to swap the word "algorithm" for "audience", and for our purposes the two give identical instructions.

**Decision:** do not build an algorithm simulator. Keep two things from the exercise: (1) track the signals YouTube names (stayed to watch, percent viewed, shares, subs per 1k) as the target metrics instead of raw views, which is what `model/analyze.py` does, and (2) keep this page current so policy changes like the repetitive-content rule get caught early.

**What would change this:** if after about 60 videos the simple model still cannot beat "predict the average" on held-out videos, then even the light quant is noise and the project should run on judgment plus retention graphs alone. If instead two or three signals predict reach well, it is worth one more step: a per-video early-warning score from first-6-hour numbers.
