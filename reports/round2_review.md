# Round 2 review: everyday adult life

One finished first video per concept, built for the 25-44, mostly female audience Studio shows. Say yes or no per concept.
Concepts and reasoning: reports/round2_slate.md. QA: reports/round2_qa.md (11 of 11 pass section 6).

| id | spin | title | caption | payoff | s | hook black | worst black s | seam (twin) | audio | notes | file |
|---|---|---|---|---|---|---|---|---|---|---|---|
| r2_01 | laundry | did 1 load. why is the pile bigger? | almost done with laundry | 7.5 s: a kid's message lands ('can you wash my blue shirt for tomorrow') and the counter jumps to 28 | 9 | 0.000 | 0.000 | 0.055 (n503dg 0.088) | asmr_glass_bowl |  | rendered/final/r2_01.mp4, r2_01_sheet.jpg |
| r2_02 | group_chat | how long has your group chat been planning one dinner? | us planning one dinner | 7.5 s: 'ok what about 2027' and everyone instantly says perfect | 9 | 0.000 | 0.001 | 0.035 (y302cg 0.055) | asmr_glass_chimes | twin y302cg is also sp02's twin (loading). keep the two spins and the twin on three different days | rendered/final/r2_02.mp4, r2_02_sheet.jpg |
| r2_03 | overthinking | how long did you spiral after 'can we talk later'? | me replying to one text | 11.3 s: she finally replies 'omg it's about her bday cake lol' | 12.8 | 0.001 | 0.001 | 0.038 (s406ag 0.063) | asmr_glass_harmonica | 12.8 s (the julia loop played twice), longer than the 9 s sweet spot; the joke needs the drafts | rendered/final/r2_03.mp4, r2_03_sheet.jpg |
| r2_04 | mental_load | you check 1 thing off and 2 more show up. same? | did one thing on my list | 7.5 s: 'lie down for 5 min' gets checked and spawns 'feel guilty about lying down' | 9 | 0.000 | 0.000 | 0.045 (n501ag 0.070) | asmr_glass_kalimba | twin n501ag is also sp06's twin | rendered/final/r2_04.mp4, r2_04_sheet.jpg |
| r2_05 | why_chain | how many whys before you say because i said so? | bedtime with my 4yo | 10.5 s: 'because i said so' ... and the kid answers 'why?' as it loops | 12 | 0.000 | 0.000 | 0.064 (y303dacg 0.093) | asmr_glass_celesta | 12 s (4 s loop x3). kid's lines on the left, parent on the right | rendered/final/r2_05.mp4, r2_05_sheet.jpg |
| r2_06 | meeting | how long was your 5 minute meeting today? | it's just a quick sync | 7.5 s: a new invite lands: 'follow-up to this meeting' | 9 | 0.000 | 0.011 | 0.073 (z113g 0.258) | asmr_glass_tuned | twin z113g is not a loop (seam 0.258); the spin dissolves back to frame one so it loops cleaner than its twin | rendered/final/r2_06.mp4, r2_06_sheet.jpg |
| r2_07 | receipt | went in for milk. what did you spend? | went in for milk | 7.5 s: stamped at the bottom: 'you saved $0.40!' | 9 | 0.000 | 0.004 | 0.024 (n504cg 0.032) | asmr_glass | $ prices: reads fine abroad but is US-flavoured. 8-frame seam dissolve (n504cg's seam is 0.032, the tightest twin) | rendered/final/r2_07.mp4, r2_07_sheet.jpg |
| r2_08 | payday | how many days does your paycheck last? | payday lasted 7 minutes | 7.5 s: 'next payday in 13 days', balance red at $3.12 | 9 | 0.000 | 0.044 | 0.057 (s403ag 0.103) | asmr_glass_bowl | same $ note. groceries line is the r2_07 receipt total ($153.73), a callback if both post | rendered/final/r2_08.mp4, r2_08_sheet.jpg |
| r2_09 | phone_time | what's your phone time today? no lying | just checking one thing | 7.5 s: weekly report notification: 'phone use up 41% from last week' | 9 | 0.000 | 0.000 | 0.097 (z112g 0.393) | asmr_glass_chimes | twin z112g is also sp05b's twin (being rendered by the other worker) | rendered/final/r2_09.mp4, r2_09_sheet.jpg |
| r2_10 | sunday_scaries | what time do your sunday scaries kick in? | sunday 4pm and it starts | 7.5 s: 'tomorrow 8:00 am: weekly planning' as the bar hits 0% | 9 | 0.000 | 0.000 | 0.041 (y301 0.055) | asmr_glass_harmonica | built on a fresh ease-C re-render of the public y301 (no local y301 file), not the exact uploaded picture | rendered/final/r2_10.mp4, r2_10_sheet.jpg |
| r2_11 | body_30s | what did you hurt doing absolutely nothing? | my body after turning 30 | 7.5 s: last row: doctor, "that's just age" | 9 | 0.103 | 0.204 | 0.081 (n506g 0.391) | asmr_glass_kalimba | icy burning ship with big black hull: hook black 0.103 (limit 0.15), the darkest opener of the round | rendered/final/r2_11.mp4, r2_11_sheet.jpg |

## Watch for

- Text size: chat bubbles, notification bodies and the receipt are 38-52 px on a 1080 frame (13-17 px on a 360 px phone preview). Readable, but smaller than the captions. Check on a phone that the jokes land without pausing.
- Sound: each concept is a glass variant with soft glass taps at its message/notification moments, at irregular times (QA measured no run of more than 2 equal gaps). r2_04 and r2_07 have the busiest tap tracks (24 and 17 onsets). Listen for clutter.
- Twin reuse: 7 of 11 twins are also round 1 twins. Spins on a shared twin must not share a day with that twin or with each other.
- All captions are `relatable`, so round 2 does not vary caption_kind.
- Glass variants repeat (7 variants, 11 concepts): bowl r2_01/r2_08, chimes r2_02/r2_09, harmonica r2_03/r2_10, kalimba r2_04/r2_11. Keep repeats on different days.
- Nothing is uploaded. specs/r2_*.json, plan/new_rows/round2.csv and round2_features.csv are on branch round2, not merged.
